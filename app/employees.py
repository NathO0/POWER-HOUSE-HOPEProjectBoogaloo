"""Employees: the list (S3-DEV-03) and the Add and Edit form (S3-DEV-04), part of the
Human Resources module.

The list shows each employee's department and job TODAY, read from the database
(S3-DBA-01), never worked out here: Users read the employee_current_job view, and
Admins read the employee table with employee_job_as_of(), so deleted employees
can appear under their tabs too.

There is no salary here on purpose. Salary belongs to the job history and is
shown only with the View Job History right (S3-DEV-08).
"""
import datetime
import re

from app.db import get_connection
from app.listing import (
    MAX_DATE,
    MIN_DATE,
    STATUSES,
    TODAY_SQL,
    clean_text,
    like_pattern,
    page_bounds,
    parse_date,
    split_stamp,
)

PAGE_SIZE = 25
MAX_SEARCH = 100
DEFAULT_SORT = "name"

# The sizes of the employee columns (empNo VARCHAR(5), lastName and firstName VARCHAR(15))
MAX_EMPNO = 5
MAX_LASTNAME = 15
MAX_FIRSTNAME = 15
EMPNO_RE = re.compile(r"[A-Za-z0-9]{1,5}")
GENDERS = {"F": "Female", "M": "Male"}  # gender CHAR(1), CHECK (gender in ('M','F'))

# Sanity checks on the dates, so a mistyped year is caught. Every sample and demo
# employee passes them (the youngest was 17 when hired).
MIN_AGE_AT_HIRE = 15     # the youngest working age under Philippine law
HIRE_DAYS_AHEAD = 365    # a hire can be entered up to a year before the start date

# The right behind each action (S1-DBA-05 catalogue). The buttons and the server
# checks both read this table, so they cannot disagree. Delete comes with S3-DEV-05.
RIGHTS = {"add": "hr.empAdd", "edit": "hr.empEdit"}

# What create_employee and update_employee report
OK = "ok"
NOT_FOUND = "not_found"
DUPLICATE = "duplicate"
DELETED_DUPLICATE = "deleted_duplicate"      # the number belongs to a deleted employee
HIRED_AFTER_LEAVING = "hired_after_leaving"  # the hire date is after the separation date
HIRED_AFTER_FIRST_JOB = "hired_after_first_job"  # the job history starts before the hire date

# The employment filter. Leaving the company is not the same as a deleted record
# (guide 2.3): someone who left is still an active record until it is deleted.
EMPLOYMENT = {
    "employed": f"(e.sepdate IS NULL OR e.sepdate > {TODAY_SQL})",
    "left": f"e.sepdate <= {TODAY_SQL}",
}
EMPLOYMENT_LABELS = [("", "Employed and left"), ("employed", "Still employed"), ("left", "Left the company")]

# The Job filter's choice for employees who have no job history yet
NO_JOB = "none"

# What each sort key orders by, in order. Only these fixed pieces go into the SQL.
SORT_COLUMNS = {
    "empno": ["e.empno"],
    "name": ["lower(e.lastname)", "lower(e.firstname)"],
    "department": ["lower(e.deptname)", "lower(e.lastname)", "lower(e.firstname)"],
    "job": ["lower(e.jobdesc)", "lower(e.lastname)", "lower(e.firstname)"],
    "hiredate": ["e.hiredate"],
    "sepdate": ["e.sepdate"],
}

# Both sources give the same columns, so the filters and the page query are shared.
USER_SOURCE = """(SELECT empno, lastname, firstname, hiredate, sepdate, jobcode, jobdesc, deptcode, deptname,
                         job_since, FALSE AS is_deleted, NULL::varchar AS stamp
                    FROM employee_current_job) e"""
ADMIN_SOURCE = """(SELECT x.empno, x.lastname, x.firstname, x.hiredate, x.sepdate, cj.jobcode, cj.jobdesc, cj.deptcode,
                          cj.deptname, cj.effdate AS job_since, x.is_deleted, x.stamp
                     FROM employee x
                     LEFT JOIN LATERAL employee_job_as_of(x.empno) cj ON TRUE) e"""

STATUS_KEEP = {"active": "NOT e.is_deleted", "inactive": "e.is_deleted", "all": "TRUE"}


def filter_choices():
    """The departments and jobs the filters offer: the active ones, by name.

    A current job never points to a deleted department or job, because the
    database refuses to delete one that active job history uses (S3-DBA-04).
    """
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT deptcode, deptname FROM department_active ORDER BY lower(deptname), deptcode")
            departments = [{"code": c, "name": n or c} for c, n in cur.fetchall()]
            cur.execute("SELECT jobcode, jobdesc FROM job_active ORDER BY lower(jobdesc), jobcode")
            jobs = [{"code": c, "name": n or c} for c, n in cur.fetchall()]
    finally:
        conn.close()
    return departments, jobs


def employee_page(term, dept, job, employment, sort, descending, page, status="active", with_status=False,
                  page_size=PAGE_SIZE):
    """One page of employees that match the search, the filters and the status tab.

    term     found anywhere in the employee number, last name or first name, ignoring case
             (the three columns S3-DBA-06 indexed)
    dept     a department code: employees whose job today is in it
    job      a job code, or NO_JOB for employees with no job history yet
    employment  "employed", "left", or "" for everyone

    Unknown filter values are ignored; the caller passes only codes it offered.
    with_status is True only for Admins and Superadmins, who also see deleted employees.
    Returns the same dict shape as the other list pages.
    """
    if not with_status or status not in STATUSES:
        status = "active"
    source = ADMIN_SOURCE if with_status else USER_SOURCE
    direction = "DESC" if descending else "ASC"
    order = ", ".join(f"{column} {direction} NULLS LAST" for column in SORT_COLUMNS.get(sort, SORT_COLUMNS[DEFAULT_SORT]))

    conditions, params = [], []
    if term:
        pattern = like_pattern(term)
        conditions.append("(e.empno ILIKE %s ESCAPE '!' OR e.lastname ILIKE %s ESCAPE '!' OR e.firstname ILIKE %s ESCAPE '!')")
        params += [pattern, pattern, pattern]
    if dept:
        conditions.append("e.deptcode = %s")
        params.append(dept)
    if job == NO_JOB:
        conditions.append("e.jobcode IS NULL")
    elif job:
        conditions.append("e.jobcode = %s")
        params.append(job)
    if employment in EMPLOYMENT:
        conditions.append(EMPLOYMENT[employment])
    where = " AND ".join(conditions) or "TRUE"

    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            counts = None
            if with_status:
                cur.execute(
                    f"""SELECT count(*) FILTER (WHERE NOT e.is_deleted), count(*) FILTER (WHERE e.is_deleted), count(*)
                          FROM {source} WHERE {where}""",
                    params,
                )
                counts = dict(zip(STATUSES, cur.fetchone()))
                total = counts[status]
            else:
                cur.execute(f"SELECT count(*) FROM {source} WHERE {where}", params)
                total = cur.fetchone()[0]
            pages, page = page_bounds(total, page, page_size)

            cur.execute(
                f"""SELECT e.empno, e.lastname, e.firstname, e.deptcode, e.deptname, e.jobcode, e.jobdesc, e.job_since,
                           e.hiredate, e.sepdate, e.sepdate <= {TODAY_SQL} AS has_left, e.is_deleted, e.stamp
                      FROM {source}
                     WHERE {STATUS_KEEP[status]} AND {where}
                     ORDER BY {order}, e.empno ASC
                     LIMIT %s OFFSET %s""",
                params + [page_size, (page - 1) * page_size],
            )
            rows = []
            for r in cur.fetchall():
                row = {
                    "empno": r[0], "lastname": r[1], "firstname": r[2], "deptcode": r[3], "deptname": r[4],
                    "jobcode": r[5], "jobdesc": r[6], "job_since": r[7], "hiredate": r[8], "sepdate": r[9],
                    "has_left": bool(r[10]), "is_deleted": r[11], "stamp": r[12],
                }
                if with_status:
                    row["stamp_parts"] = split_stamp(r[12])
                rows.append(row)
    finally:
        conn.close()

    first = (page - 1) * page_size + 1 if rows else 0
    return {
        "rows": rows, "total": total, "page": page, "pages": pages, "first": first,
        "last": first + len(rows) - 1 if rows else 0, "status": status, "counts": counts,
    }


def years_before(day, years):
    """The same day the given number of years earlier (29 February becomes 28 February)."""
    try:
        return day.replace(year=day.year - years)
    except ValueError:
        return day.replace(year=day.year - years, day=28)


def clean_employee(data, creating, today):
    """Check what the form sent. Returns (values, errors) like clean_customer.

    Every field is required. The number is only read when adding: it is the
    primary key, and job history, sales and accounts point to it, so it never
    changes. today is today's date in the Philippines (listing.today()).
    The checks that need the database (separation date, job history) are in
    update_employee.
    """
    values, errors = {}, {}
    if creating:
        raw = data.get("empno")
        empno = raw.strip().upper() if isinstance(raw, str) else ""
        if not empno:
            errors["empno"] = "Employee number is required."
        elif not EMPNO_RE.fullmatch(empno):
            errors["empno"] = f"Use 1 to {MAX_EMPNO} letters or digits."
        else:
            values["empno"] = empno

    for field, label, limit in (("lastname", "Last name", MAX_LASTNAME), ("firstname", "First name", MAX_FIRSTNAME)):
        value, error = clean_text(data.get(field), label, limit)
        if error:
            errors[field] = error
        else:
            values[field] = value

    raw = data.get("gender")
    gender = raw.strip().upper() if isinstance(raw, str) else ""
    if not gender:
        errors["gender"] = "Gender is required."
    elif gender not in GENDERS:
        errors["gender"] = "Choose Female or Male."
    else:
        values["gender"] = gender

    dates = {}
    for field, label in (("birthdate", "Birth date"), ("hiredate", "Hire date")):
        raw = data.get(field)
        if not isinstance(raw, str) or not raw.strip():
            errors[field] = f"{label} is required."
            continue
        day = parse_date(raw)
        if day is None:
            errors[field] = f"Enter a real date between {MIN_DATE} and {MAX_DATE}."
        else:
            dates[field] = day

    birth, hire = dates.get("birthdate"), dates.get("hiredate")
    if birth is not None and birth > today:
        errors["birthdate"] = "Birth date cannot be in the future."
        birth = None
    if hire is not None and hire > today + datetime.timedelta(days=HIRE_DAYS_AHEAD):
        errors["hiredate"] = f"Hire date can be at most a year ahead (on or before {today + datetime.timedelta(days=HIRE_DAYS_AHEAD)})."
        hire = None
    if birth is not None and hire is not None:
        latest_birth = years_before(hire, MIN_AGE_AT_HIRE)
        if birth > latest_birth:
            errors["birthdate"] = (f"The employee must be at least {MIN_AGE_AT_HIRE} on the hire date, "
                                   f"so the birth date must be on or before {latest_birth}.")
    if "birthdate" not in errors and birth is not None:
        values["birthdate"] = birth
    if "hiredate" not in errors and hire is not None:
        values["hiredate"] = hire
    return values, errors


def employee_json(empno, values, sepdate=None):
    """An employee as the API returns it: dates as YYYY-MM-DD text."""
    return {
        "empno": empno,
        "lastname": values["lastname"],
        "firstname": values["firstname"],
        "gender": values["gender"],
        "birthdate": values["birthdate"].isoformat() if values["birthdate"] else None,
        "hiredate": values["hiredate"].isoformat() if values["hiredate"] else None,
        "sepdate": sepdate.isoformat() if sepdate else None,
    }


def get_employee(empno):
    """One active employee, or None."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """SELECT empno, lastname, firstname, gender, birthdate, hiredate, sepdate
                     FROM employee WHERE empno = %s AND NOT is_deleted""",
                (empno,),
            )
            row = cur.fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    return employee_json(row[0], {"lastname": row[1], "firstname": row[2], "gender": row[3],
                                  "birthdate": row[4], "hiredate": row[5]}, row[6])


def create_employee(values, actor_name):
    """Add an employee. Returns OK, DUPLICATE or DELETED_DUPLICATE. The number counts
    as taken whatever its case, and also when it belongs to a deleted employee.
    A new employee has no job until the first job history row is added (S3-DEV-06)."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            cur.execute("SELECT is_deleted FROM employee WHERE upper(empno) = upper(%s)", (values["empno"],))
            existing = cur.fetchone()
            if existing is not None:
                return DELETED_DUPLICATE if existing[0] else DUPLICATE
            cur.execute(
                """INSERT INTO employee (empno, lastname, firstname, gender, birthdate, hiredate)
                   VALUES (%s, %s, %s, %s, %s, %s)
                   ON CONFLICT (empno) DO NOTHING RETURNING empno""",
                (values["empno"], values["lastname"], values["firstname"], values["gender"],
                 values["birthdate"], values["hiredate"]),
            )
            return OK if cur.fetchone() is not None else DUPLICATE
    finally:
        conn.close()


def update_employee(empno, values, actor_name):
    """Change an active employee's name, gender and dates.

    Returns (result, detail): (OK, sepdate), (NOT_FOUND, None),
    (HIRED_AFTER_LEAVING, sepdate) when the new hire date is after the separation
    date, or (HIRED_AFTER_FIRST_JOB, first job date) when the job history starts
    before the new hire date. The row is locked while it is checked, so a
    separation date or job record saved at the same moment cannot slip past.
    """
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            cur.execute("SELECT sepdate FROM employee WHERE empno = %s AND NOT is_deleted FOR UPDATE", (empno,))
            row = cur.fetchone()
            if row is None:
                return NOT_FOUND, None
            sepdate = row[0]
            if sepdate is not None and values["hiredate"] > sepdate:
                return HIRED_AFTER_LEAVING, sepdate
            cur.execute("SELECT min(effdate) FROM jobhistory WHERE empno = %s AND NOT is_deleted", (empno,))
            first_job = cur.fetchone()[0]
            if first_job is not None and values["hiredate"] > first_job:
                return HIRED_AFTER_FIRST_JOB, first_job
            cur.execute(
                """UPDATE employee SET lastname = %s, firstname = %s, gender = %s, birthdate = %s, hiredate = %s
                    WHERE empno = %s AND NOT is_deleted""",
                (values["lastname"], values["firstname"], values["gender"], values["birthdate"],
                 values["hiredate"], empno),
            )
            return OK, sepdate
    finally:
        conn.close()
