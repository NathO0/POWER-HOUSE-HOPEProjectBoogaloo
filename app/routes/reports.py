"""Reports module (Sprint 4): the Reports page, part 1 (S4-DEV-04: Product Master List,
Active Employees, All Employees, Employee Job History) and part 2 (S4-DEV-05: Top
Customers, Top Products, Top Sales, each for a period and a Top N).

Every report checks its own right on the server (RIGHTS in app/reports.py). Each page
can be printed or saved as a PDF from the browser's print dialog; the print layout is
in templates/partials/_report_style.html.
"""
from flask import Blueprint, abort, current_app, render_template, request, url_for
from psycopg2 import errors

from app import reports
from app.employees import GENDERS
from app.listing import parse_date
from app.navigation import build_nav, module_access
from app.permissions import (
    SALARY_RIGHT,
    checks_module_inside,
    has_module_access,
    has_right,
    right_required,
    shows_salary_when_allowed,
)
from app.security import current_user, login_required

reports_bp = Blueprint("reports", __name__)


def report_context(endpoint=None):
    """What every Reports page needs: the sidebar, the reports this person may run (the
    sub-menu), the rights they hold, and who runs the report when."""
    user = current_user()
    modules = module_access(user)
    module = next((m for m in modules if m["module_code"] == "reports"), None)
    granted = {r["perm_code"] for r in module["rights"] if r["granted"]} if module else set()
    built, waiting = reports.reports_for(granted)
    day, time = reports.run_at()
    return {
        "nav": build_nav(user, modules),
        "report_links": built,
        "waiting": waiting,
        "granted": granted,
        "report": reports.report_info(endpoint) if endpoint else None,
        "run_day": day,
        "run_time": time,
        "run_by": f"{user['first_name']} {user['last_name']}".strip() or user["email"],
        "genders": GENDERS,
    }


@reports_bp.get("/reports")
@login_required
@checks_module_inside("reports")
def report_list():
    """The reports this person may run, each with what it shows."""
    context = report_context()
    if not context["granted"]:
        abort(403)
    return render_template("reports.html", **context)


@reports_bp.get("/reports/product-master")
@right_required(reports.RIGHTS["product_master"])
def product_master():
    rows = reports.product_master()
    return render_template("report_products.html", rows=rows, unpriced=sum(1 for r in rows if r["current_unitprice"] is None),
                           **report_context("reports.product_master"))


@reports_bp.get("/reports/active-employees")
@right_required(reports.RIGHTS["active_employees"])
def active_employees():
    return render_template("report_employees.html", rows=reports.active_employees(), include_left=False,
                           **report_context("reports.active_employees"))


@reports_bp.get("/reports/all-employees")
@right_required(reports.RIGHTS["all_employees"])
def all_employees():
    rows = reports.all_employees()
    return render_template("report_employees.html", rows=rows, include_left=True,
                           separated=sum(1 for r in rows if r["employment_status"] == "Separated"),
                           **report_context("reports.all_employees"))


@reports_bp.get("/reports/employee-job-history")
@shows_salary_when_allowed
@right_required(reports.RIGHTS["employee_job_history"])
def employee_job_history():
    """Every employee's job records, or one employee's (?employee=) or one department's
    (?department=). Salaries show only for View Job History (S3-DEV-08); without it the
    column is left out of the page and the printout."""
    context = report_context("reports.employee_job_history")
    people, departments = reports.job_history_choices()

    # Only a value the filter offers is used; anything else is ignored
    empno = request.args.get("employee", "").strip().upper()
    deptcode = request.args.get("department", "").strip().upper()
    person = next((p for p in people if p["empno"] == empno), None) if reports.EMPNO_RE.fullmatch(empno) else None
    department = next((d for d in departments if d["deptcode"] == deptcode), None) if reports.DEPTCODE_RE.fullmatch(deptcode) else None

    groups = reports.employee_job_history(person["empno"] if person else None, department["deptcode"] if department else None)
    return render_template(
        "report_job_history.html",
        groups=groups,
        row_count=sum(len(g["rows"]) for g in groups),
        people=people,
        departments=departments,
        person=person,
        department=department,
        # View Job History is an HR right, so it is checked on its own (Superadmins hold it)
        show_salary=has_right(SALARY_RIGHT),
        clear_url=url_for("reports.employee_job_history"),
        **context,
    )


# ---- Top Customers, Top Products, Top Sales (S4-DEV-05) ----------------------------------------------

TOO_LARGE = ("The amounts in this period add up to more than 9,999,999,999.99, more than the report can "
             "add up. Choose a shorter period.")


def top_page(kind, endpoint):
    """The page of one Top report. ?from= and ?to= are the period (both days included; either
    may be left blank, and a reversed range is read the right way round), and ?top= is Top N."""
    date_from = parse_date(request.args.get("from", ""))
    date_to = parse_date(request.args.get("to", ""))
    problems = []
    for name, value, parsed in (("From", request.args.get("from", ""), date_from), ("To", request.args.get("to", ""), date_to)):
        if value.strip() and parsed is None:
            problems.append(f"{name} is not a real date, so it is left open.")
    if date_from and date_to and date_from > date_to:
        date_from, date_to = date_to, date_from  # a reversed range still means the same days
    top_n, problem = reports.clean_top_n(request.args.get("top"))
    if problem:
        problems.append(problem)

    try:
        rows, totals = reports.top_report(kind, date_from, date_to, top_n)
    except errors.NumericValueOutOfRange:
        # The DB Admin's functions hold totals as numeric(12,2); a period can add up to more
        current_app.logger.warning("Top %s report: totals too large for %s to %s", kind, date_from, date_to)
        rows, totals = [], None
        problems.append(TOO_LARGE)

    return render_template(
        "report_top.html",
        kind=kind,
        rows=rows,
        totals=totals,
        date_from=date_from,
        date_to=date_to,
        top_n=top_n,
        top_n_max=reports.TOP_N_MAX,
        problems=problems,
        # Top Sales links each sale to its page for people who may open Sales
        can_open_sales=kind == "sales" and has_module_access("sales"),
        **report_context(endpoint),
    )


@reports_bp.get("/reports/top-customers")
@right_required(reports.RIGHTS["top_customers"])
def top_customers():
    return top_page("customers", "reports.top_customers")


@reports_bp.get("/reports/top-products")
@right_required(reports.RIGHTS["top_products"])
def top_products():
    return top_page("products", "reports.top_products")


@reports_bp.get("/reports/top-sales")
@right_required(reports.RIGHTS["top_sales"])
def top_sales():
    return top_page("sales", "reports.top_sales")
