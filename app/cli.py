"""Developer commands. Run them from the project root:

    flask --app app rights        every route, and the sign-in, role, module or right it needs
"""
import sys

import click

from app.permissions import SALARY_RIGHT

# Endpoints anyone may call: signing in and out, registering, and the password links
PUBLIC_WRITES = {
    "/api/register",
    "/api/login",
    "/api/logout",
    "/api/set-password",
    "/api/forgot-password",
    "/api/reset-password",
}
WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
# Every route under these addresses belongs to that module, and must check a right in it
MODULE_PATHS = {
    "/customers": "customer",
    "/api/customers": "customer",
    "/products": "product",
    "/api/products": "product",
    "/prices": "product",
    "/api/prices": "product",
    "/hr": "hr",
    "/api/departments": "hr",
    "/api/jobs": "hr",
    "/api/employees": "hr",
    "/api/job-history": "hr",
    "/sales": "sales",
    "/api/sales": "sales",
    "/reports": "reports",
}


def screen_rights():
    """Every right that a built screen's RIGHTS table names. Each must be checked by
    some route. Add a screen's module here when it is built."""
    from app import customers, departments, employees, jobhistory, jobs, payments, prices, products, reports, saleitems, sales

    tables = [customers.RIGHTS, products.RIGHTS, prices.RIGHTS, departments.RIGHTS, jobs.RIGHTS, employees.RIGHTS,
              jobhistory.RIGHTS, sales.RIGHTS, saleitems.RIGHTS, payments.RIGHTS, reports.RIGHTS]
    return {code for table in tables for code in table.values()}


def module_of(path):
    for prefix, module in MODULE_PATHS.items():
        if path == prefix or path.startswith(prefix + "/"):
            return module
    return None


def requirement(view):
    """What the route checks before it runs, in words."""
    parts = []
    roles = getattr(view, "required_roles", None)
    if roles:
        parts.append("role " + " or ".join(roles))
    right = getattr(view, "required_right", None)
    if right:
        parts.append("right " + " and ".join((right,) + getattr(view, "also_required", ())))
    module = getattr(view, "required_module", None)
    if module:
        parts.append("any " + module + " right")
    if not parts and getattr(view, "requires_login", False):
        parts.append("signed in")
    if getattr(view, "shows_salary", False):
        parts.append("shows salary")
    elif getattr(view, "shows_salary_inside", False):
        parts.append("salary only for " + SALARY_RIGHT)
    return ", ".join(parts) or "anyone"


def register(app):
    @app.cli.command("rights")
    def rights_command():
        """List every route with what it needs, and fail if an action is not guarded.

        It fails when a route that changes data (POST, PUT, PATCH or DELETE) is
        neither public on purpose nor checked by a role or right, when a route asks
        for a right the database does not have, when a right in a built screen's
        RIGHTS table is not checked by any route, when a route checks a right of
        another module, or when a route marked @shows_salary does not check View Job
        History (S3-DEV-08).
        """
        problems, used = [], set()
        rows = []
        for rule in sorted(app.url_map.iter_rules(), key=lambda r: (r.rule, sorted(r.methods))):
            if rule.endpoint == "static":
                continue
            view = app.view_functions[rule.endpoint]
            methods = sorted(m for m in rule.methods if m not in ("HEAD", "OPTIONS"))
            needs = requirement(view)
            right = getattr(view, "required_right", None)
            if right:
                used.add(right)
                used.update(getattr(view, "also_required", ()))
            rows.append((", ".join(methods), rule.rule, needs))
            if getattr(view, "shows_salary", False) and right != SALARY_RIGHT:
                problems.append(f"{rule.rule} shows salaries but does not check {SALARY_RIGHT} (View Job History)")
            writes = WRITE_METHODS.intersection(methods)
            guarded = getattr(view, "required_right", None) or getattr(view, "required_roles", None)
            if writes and rule.rule not in PUBLIC_WRITES and not guarded:
                problems.append(f"{', '.join(sorted(writes))} {rule.rule} changes data but checks no role or right")

        width = max(len(r[1]) for r in rows)
        for methods, path, needs in rows:
            click.echo(f"{methods:<14} {path:<{width}}  {needs}")

        # Compare with the rights catalogue in the database
        from app.db import get_connection

        conn = get_connection()
        try:
            with conn, conn.cursor() as cur:
                cur.execute("SELECT perm_code, module_code FROM permission WHERE NOT is_deleted")
                catalogue = dict(cur.fetchall())
        finally:
            conn.close()
        for rule in app.url_map.iter_rules():
            expected = module_of(rule.rule)
            if expected is None:
                continue
            view = app.view_functions[rule.endpoint]
            right = getattr(view, "required_right", None)
            module = getattr(view, "required_module", None) or catalogue.get(right)
            if module != expected:
                problems.append(f"{rule.rule} belongs to the {expected} module but does not check a {expected} right")
            for code in getattr(view, "also_required", ()):
                if catalogue.get(code) != expected:
                    problems.append(f"{rule.rule} belongs to the {expected} module but also needs {code}")
        for code in sorted(used - set(catalogue)):
            problems.append(f"a route checks the right {code}, which is not in the permission table")
        needed = screen_rights()
        for code in sorted(needed - set(catalogue)):
            problems.append(f"a screen's RIGHTS table names {code}, which is not in the permission table")
        for code in sorted(needed - used):
            problems.append(f"the right {code} is on a screen but not checked by any route")
        not_built = sorted(set(catalogue) - needed)

        click.echo("")
        if problems:
            for problem in problems:
                click.echo("PROBLEM  " + problem)
            sys.exit(1)
        click.echo(
            f"OK: every route that changes data is guarded, all {len(needed)} rights of the built screens are "
            f"checked by a route, and every route checks a right of its own module."
        )
        salary = sorted(r.rule for r in app.url_map.iter_rules() if getattr(app.view_functions[r.endpoint], "shows_salary", False))
        inside = sorted(r.rule for r in app.url_map.iter_rules()
                        if getattr(app.view_functions[r.endpoint], "shows_salary_inside", False))
        click.echo(f"Salary: {len(salary)} route(s) show salaries, each behind {SALARY_RIGHT} (View Job History): "
                   + ", ".join(salary) + f". {len(inside)} page(s) add them only for {SALARY_RIGHT} in their own code: "
                   + ", ".join(inside) + ".")
        if not_built:
            click.echo(f"Not built yet ({len(not_built)} rights): " + ", ".join(not_built))
        else:
            click.echo("Every right in the catalogue is used by a screen.")
