"""Employees: the list (S3-DEV-03), the Add and Edit form (S3-DEV-04), delete, restore
and the separation date (S3-DEV-05), and the profile (S3-DEV-07), part of the Human
Resources module.

Leaving the company and deleting the record are different things (guide 2.3). Someone
who left gets a separation date and stays an active record, with their job history and
sales. Deleting is for a record entered by mistake, and the database refuses it while
job history, sales or a user account point to the employee (S3-DBA-04).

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
from app.records import set_record_deleted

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
LEAVE_DAYS_AHEAD = 365   # and a separation up to a year before the last day

# The right behind each action (S1-DBA-05 catalogue). The buttons and the server
# checks both read this table, so they cannot disagree.
RIGHTS = {"add": "hr.empAdd", "edit": "hr.empEdit", "delete": "hr.empDelete"}
DELETE_RIGHT_NAME = "Delete Employee"

# What create_employee and update_employee report
OK = "ok"
NOT_FOUND = "not_found"
DUPLICATE = "duplicate"
DELETED_DUPLICATE = "deleted_duplicate"      # the number belongs to a deleted employee
HIRED_AFTER_LEAVING = "hired_after_leaving"  # the hire date is after the separation date
HIRED_AFTER_FIRST_JOB = "hired_after_first_job"  # the job history starts before the hire date
LEFT_BEFORE_HIRE = "left_before_hire"            # the separation date is before the hire date
LEFT_BEFORE_JOB_CHANGE = "left_before_job_change"  # a job history row starts after the separation date
LEFT_BEFORE_SALE = "left_before_sale"            # a sale is dated after the separation date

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
    The separation date is optional and only read on Edit, and only when the form
    sends it: empty clears it (the person is employed again), and leaving it out keeps
    it. The checks that need the database (job history, sales) are in update_employee.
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

    if not creating and "sepdate" in data:
        raw = data.get("sepdate")
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            values["sepdate"] = None
        else:
            day = parse_date(raw)
            latest = today + datetime.timedelta(days=LEAVE_DAYS_AHEAD)
            if day is None:
                errors["sepdate"] = f"Enter a real date between {MIN_DATE} and {MAX_DATE}, or leave it empty."
            elif day > latest:
                errors["sepdate"] = f"Separation date can be at most a year ahead (on or before {latest})."
            elif hire is not None and day < hire:
                errors["sepdate"] = f"Separation date must be on or after the hire date ({hire})."
            else:
                values["sepdate"] = day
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
    """Change an active employee's name, gender and dates, and the separation date
    when values holds one (None clears it).

    Returns (result, detail):
      (OK, the separation date now saved)
      (NOT_FOUND, None)
      (HIRED_AFTER_LEAVING, sepdate)       the hire date is after the kept separation date
      (HIRED_AFTER_FIRST_JOB, date)        the job history starts before the new hire date
      (LEFT_BEFORE_JOB_CHANGE, date)       a job history row starts after the new separation date
      (LEFT_BEFORE_SALE, (date, transno))  a sale is dated after the new separation date
    The row is locked while it is checked, so a job record or sale saved at the same
    moment by another screen cannot slip past.
    """
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            cur.execute("SELECT sepdate FROM employee WHERE empno = %s AND NOT is_deleted FOR UPDATE", (empno,))
            row = cur.fetchone()
            if row is None:
                return NOT_FOUND, None
            changing_sepdate = "sepdate" in values
            sepdate = values["sepdate"] if changing_sepdate else row[0]
            if not changing_sepdate and sepdate is not None and values["hiredate"] > sepdate:
                return HIRED_AFTER_LEAVING, sepdate
            cur.execute("SELECT min(effdate), max(effdate) FROM jobhistory WHERE empno = %s AND NOT is_deleted", (empno,))
            first_job, last_job = cur.fetchone()
            if first_job is not None and values["hiredate"] > first_job:
                return HIRED_AFTER_FIRST_JOB, first_job
            if changing_sepdate and sepdate is not None:
                # Nobody changes jobs or makes a sale after leaving
                if last_job is not None and last_job > sepdate:
                    return LEFT_BEFORE_JOB_CHANGE, last_job
                cur.execute(
                    """SELECT salesdate, transno FROM sales WHERE empno = %s AND NOT is_deleted AND salesdate > %s
                        ORDER BY salesdate DESC, transno DESC LIMIT 1""",
                    (empno, sepdate),
                )
                sale = cur.fetchone()
                if sale is not None:
                    return LEFT_BEFORE_SALE, (sale[0], sale[1])
            cur.execute(
                """UPDATE employee SET lastname = %s, firstname = %s, gender = %s, birthdate = %s, hiredate = %s,
                          sepdate = %s
                    WHERE empno = %s AND NOT is_deleted""",
                (values["lastname"], values["firstname"], values["gender"], values["birthdate"],
                 values["hiredate"], sepdate, empno),
            )
            return OK, sepdate
    finally:
        conn.close()


def set_employee_deleted(empno, deleted, actor_name):
    """Soft-delete or restore one employee (see set_record_deleted in app/records.py).
    The database refuses to delete an employee while active job history, sales or a
    user account point to them, and its reason ("2 active job history row(s), 0 active
    sale(s) and 0 active account(s) still exist for this employee.") comes back in
    "detail". Restoring keeps the separation date, the job history stays as it was."""
    return set_record_deleted("employee", empno, deleted, actor_name)



def months_between(start, end):
    """Whole months from start to end (end not included)."""
    months = (end.year - start.year) * 12 + (end.month - start.month)
    if end.day < start.day:
        months -= 1
    return months


def span_text(start, end):
    """How long from start to end (end not included), in plain words: "1 year 2 months",
    "5 months", "12 days". Empty when end is not after start."""
    if end <= start:
        return ""
    months = months_between(start, end)
    if months < 1:
        days = (end - start).days
        return f"{days} day{'s' if days != 1 else ''}"
    years, months = divmod(months, 12)
    parts = []
    if years:
        parts.append(f"{years} year{'s' if years != 1 else ''}")
    if months:
        parts.append(f"{months} month{'s' if months != 1 else ''}")
    return " ".join(parts)


def employee_profile(empno, with_deleted, today):
    """One employee for the profile page (S3-DEV-07), or None if there is no such employee
    (or they are deleted and with_deleted is False).

    Holds everything about the person except salary: name, gender, birth date and age,
    hire and separation dates, length of service, the job and department today (from
    employee_job_as_of(), S3-DBA-01), how many active job records and sales point to
    them, and is_deleted and the stamp for Admins. Salary stays in the job timeline,
    which only View Job History may see (app/jobhistory.py, job_timeline).
    """
    source = "employee" if with_deleted else "employee_active"
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                f"""SELECT e.empno, e.lastname, e.firstname, e.gender, e.birthdate, e.hiredate, e.sepdate, e.is_deleted, e.stamp,
                           cj.jobcode, cj.jobdesc, cj.deptcode, cj.deptname, cj.effdate,
                           (SELECT count(*) FROM jobhistory h WHERE h.empno = e.empno AND NOT h.is_deleted),
                           (SELECT count(*) FROM sales s WHERE s.empno = e.empno AND NOT s.is_deleted)
                      FROM {source} e LEFT JOIN LATERAL employee_job_as_of(e.empno) cj ON TRUE
                     WHERE e.empno = %s""",
                (empno,),
            )
            row = cur.fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    (code, last, first, gender, birth, hire, sep, deleted, stamp,
     jobcode, jobdesc, deptcode, deptname, job_since, job_records, sales) = row
    has_left = sep is not None and sep <= today
    service_end = sep + datetime.timedelta(days=1) if has_left else today
    return {
        "empno": code, "lastname": last, "firstname": first,
        "name": f"{last or ''}, {first or ''}".strip(", ") or code,
        "gender": gender, "gender_name": GENDERS.get(gender, gender or ""),
        "birthdate": birth, "age": months_between(birth, today) // 12 if birth and birth <= today else None,
        "hiredate": hire, "sepdate": sep, "has_left": has_left,
        "starts_later": hire is not None and hire > today,
        "service": span_text(hire, service_end) if hire and hire <= today else "",
        "jobcode": jobcode, "jobdesc": jobdesc, "deptcode": deptcode, "deptname": deptname, "job_since": job_since,
        "job_records": job_records, "sales": sales,
        "is_deleted": deleted, "stamp": stamp, "stamp_parts": split_stamp(stamp) if with_deleted else None,
    }
