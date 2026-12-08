"""Reports (S4-DEV-04, part 1): Product Master List, Active Employees, All Employees and
Employee Job History.

Each report reads one of the DB Admin's report views (S4-DBA-03) as it is, in the
view's own order, so the screen, the printout and any other tool always agree:
  rpt_product_master        active products with today's price (price_as_of)
  rpt_active_employees      employees not deleted and not separated, with their job today
  rpt_all_employees         the same plus separated employees, with an Active or Separated status
  rpt_employee_job_history  active job history rows of employees who are not deleted
Each report has its own right (guide 3.8). Salaries in Employee Job History also need
View Job History (hr.jhView), the only right that shows salaries (S3-DEV-08).
"""
import re

from app.db import get_connection

# The seven reports of the catalogue. The first four are built here; the Top reports
# come in part 2 (S4-DEV-05). "endpoint" is the page, or None while it is not built.
CATALOGUE = [
    {"right": "reports.productMaster", "title": "Product Master List", "endpoint": "reports.product_master",
     "about": "Every active product with its unit and today's price."},
    {"right": "reports.activeEmployees", "title": "Active Employees", "endpoint": "reports.active_employees",
     "about": "Everyone working here today, with their job and department."},
    {"right": "reports.allEmployees", "title": "All Employees", "endpoint": "reports.all_employees",
     "about": "Everyone on record, including people who have left, with their last job."},
    {"right": "reports.empJobHistory", "title": "Employee Job History", "endpoint": "reports.employee_job_history",
     "about": "Each employee's jobs and transfers, newest first, for one person or department or for everyone."},
    {"right": "reports.topCustomers", "title": "Top Customers", "endpoint": None, "about": ""},
    {"right": "reports.topProducts", "title": "Top Products", "endpoint": None, "about": ""},
    {"right": "reports.topSales", "title": "Top Sales", "endpoint": None, "about": ""},
]

# The right behind each built report. The routes and the Reports page both read this,
# and `flask rights` checks that every right here is checked by a route.
RIGHTS = {r["endpoint"].split(".")[1]: r["right"] for r in CATALOGUE if r["endpoint"]}

EMPNO_RE = re.compile(r"[A-Za-z0-9]{1,5}")
DEPTCODE_RE = re.compile(r"[A-Za-z0-9]{1,3}")


def reports_for(granted):
    """(built, waiting): the built reports this person may run, and the titles of reports
    their rights cover that are not built yet."""
    built = [r for r in CATALOGUE if r["endpoint"] and r["right"] in granted]
    waiting = [r["title"] for r in CATALOGUE if not r["endpoint"] and r["right"] in granted]
    return built, waiting


def report_info(endpoint):
    """The catalogue entry of a built report, by its page."""
    return next(r for r in CATALOGUE if r["endpoint"] == endpoint)


def _rows(sql, params=()):
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(sql, params)
            names = [c.name for c in cur.description]
            return [dict(zip(names, row)) for row in cur.fetchall()]
    finally:
        conn.close()


def run_at():
    """When the report is run, in the Philippines: ("2026-12-08", "05:10 PM")."""
    row = _rows("SELECT to_char(now() AT TIME ZONE 'Asia/Manila', 'YYYY-MM-DD') AS day, "
                "to_char(now() AT TIME ZONE 'Asia/Manila', 'HH12:MI AM') AS time")[0]
    return row["day"], row["time"]


def product_master():
    """Report 1: rpt_product_master. current_unitprice is None for a product with no price yet."""
    return _rows("SELECT prodcode, description, unit, current_unitprice FROM rpt_product_master")


def active_employees():
    """Report 2: rpt_active_employees, by last name. jobcode is None for someone with no job yet."""
    return _rows("""SELECT empno, full_name, gender, birthdate, hiredate, jobcode, jobdesc, deptcode, deptname, job_since
                      FROM rpt_active_employees""")


def all_employees():
    """Report 3: rpt_all_employees, by last name, with employment_status Active or Separated."""
    return _rows("""SELECT empno, full_name, gender, birthdate, hiredate, sepdate, employment_status,
                           jobcode, jobdesc, deptcode, deptname, job_since
                      FROM rpt_all_employees""")


def job_history_choices():
    """The employees and departments the Employee Job History filters offer: those that
    appear in the report."""
    people = _rows("""SELECT DISTINCT empno, full_name, lastname, firstname FROM rpt_employee_job_history
                       ORDER BY lastname, firstname, empno""")
    departments = _rows("""SELECT DISTINCT deptcode, deptname FROM rpt_employee_job_history
                            WHERE deptcode IS NOT NULL ORDER BY deptname, deptcode""")
    return people, departments


def employee_job_history(empno=None, deptcode=None):
    """Report 4: rpt_employee_job_history in its own order (by name, then newest first),
    for one employee and/or one department (the department of each job record), or all.
    Returns the employees in order, each with their rows."""
    rows = _rows(
        """SELECT empno, full_name, hiredate, sepdate, effdate, jobcode, jobdesc, deptcode, deptname, salary
             FROM rpt_employee_job_history
            WHERE (%(empno)s::text IS NULL OR empno = %(empno)s)
              AND (%(deptcode)s::text IS NULL OR deptcode = %(deptcode)s)""",
        {"empno": empno, "deptcode": deptcode},
    )
    groups = []
    for row in rows:
        if not groups or groups[-1]["empno"] != row["empno"]:
            groups.append({"empno": row["empno"], "full_name": row["full_name"], "hiredate": row["hiredate"],
                           "sepdate": row["sepdate"], "rows": []})
        groups[-1]["rows"].append(row)
    return groups
