"""Developer commands. Run them from the project root:

    flask --app app rights        every route, and the sign-in, role, module or right it needs
"""
import sys

import click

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
# Modules whose screens are built, so each of their rights must be checked by some route
BUILT_MODULES = ("customer", "product")
# Every route under these addresses belongs to that module, and must check a right in it
MODULE_PATHS = {
    "/customers": "customer",
    "/api/customers": "customer",
    "/products": "product",
    "/api/products": "product",
    "/prices": "product",
    "/api/prices": "product",
}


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
        parts.append("right " + right)
    module = getattr(view, "required_module", None)
    if module:
        parts.append("any " + module + " right")
    if not parts and getattr(view, "requires_login", False):
        parts.append("signed in")
    return ", ".join(parts) or "anyone"


def register(app):
    @app.cli.command("rights")
    def rights_command():
        """List every route with what it needs, and fail if an action is not guarded.

        It fails when a route that changes data (POST, PUT, PATCH or DELETE) is
        neither public on purpose nor checked by a role or right, when a route asks
        for a right the database does not have, or when a right of a built module
        (Customer, Product) is not checked by any route.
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
            rows.append((", ".join(methods), rule.rule, needs))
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
        for code in sorted(used - set(catalogue)):
            problems.append(f"a route checks the right {code}, which is not in the permission table")
        for code, module in sorted(catalogue.items()):
            if module in BUILT_MODULES and code not in used:
                problems.append(f"the {module} right {code} is not checked by any route")

        click.echo("")
        if problems:
            for problem in problems:
                click.echo("PROBLEM  " + problem)
            sys.exit(1)
        click.echo(
            f"OK: every route that changes data is guarded, and all {sum(1 for m in catalogue.values() if m in BUILT_MODULES)} "
            f"Customer and Product rights are checked by a route, and every Customer and Product route checks its module."
        )
