"""Job history (S3-DEV-06): each employee's jobs, departments and salaries over time.

A row applies from its effective date until the employee's next active row
(employee_job_as_of(), S3-DBA-01). A promotion or a transfer is a new row with
a later date; a date still to come schedules the change. Editing a row is for
fixing a mistake.

Rules, besides the database's own (S3-DBA-02: one active row per employee and
date, and the primary key also counting deleted rows):
  * the employee must be active, the job and the department too;
  * the date must be on or after the hire date and, for someone who left, on or
    before the separation date (the same rules S3-DEV-04 and S3-DEV-05 check from
    the employee's side), and at most a year ahead;
  * the salary is 0 or more, at most 99,999,999.99 (salary DECIMAL(10,2)).

Salary is shown only with the View Job History right (hr.jhView): the whole
screen and every answer that holds a salary need it.
"""
import datetime
from decimal import Decimal, InvalidOperation

from psycopg2 import errors

from app.db import get_connection
from app.employees import EMPNO_RE, span_text
from app.jobs import JOBCODE_RE
from app.departments import DEPTCODE_RE
from app.listing import MAX_DATE, MIN_DATE, STATUSES, TODAY_SQL, like_pattern, page_bounds, parse_date, split_stamp
from app.permissions import SALARY_RIGHT

PAGE_SIZE = 25
MAX_SEARCH = 100
DEFAULT_SORT = "employee"
MAX_SALARY = Decimal("99999999.99")  # salary DECIMAL(10,2)
CHANGE_DAYS_AHEAD = 365              # a change can be scheduled up to a year ahead

# The rights behind each action (S1-DBA-05 catalogue). The buttons and the server
# checks both read this table, so they cannot disagree. "view" opens the screen.
RIGHTS = {"view": SALARY_RIGHT, "add": "hr.jhAdd", "edit": "hr.jhEdit", "delete": "hr.jhDelete"}
DELETE_RIGHT_NAME = "Delete Job History"

# What the changes report
OK = "ok"
NOT_FOUND = "not_found"
ALREADY_DELETED = "already_deleted"
ALREADY_ACTIVE = "already_active"
EMPLOYEE_NOT_FOUND = "employee_not_found"
EMPLOYEE_DELETED = "employee_deleted"
JOB_UNAVAILABLE = "job_unavailable"          # no such job, or it is deleted
DEPT_UNAVAILABLE = "dept_unavailable"        # no such department, or it is deleted
BEFORE_HIRE = "before_hire"                  # detail: the hire date
AFTER_LEAVING = "after_leaving"              # detail: the separation date
DATE_TAKEN = "date_taken"                    # another active row starts that day; detail: its job
DELETED_TWIN = "deleted_twin"                # a deleted row has the same job and date

# What each sort key orders by, in order. Only these fixed pieces go into the SQL.
SORT_COLUMNS = {
    "employee": ["lower(e.lastname)", "lower(e.firstname)", "h.empno"],
    "effdate": ["h.effdate"],
    "salary": ["h.salary"],
}
STATUS_KEEP = {"active": "NOT h.is_deleted", "inactive": "h.is_deleted", "all": "TRUE"}


def salary_text(amount):
    """99999999.99 as "99,999,999.99"."""
    return f"{amount:,.2f}"


def key_from_url(empno, jobcode, effdate):
    """(EMPNO, JOBCODE, date) from the address, or None when any part is malformed."""
    day = parse_date(effdate)
    if not EMPNO_RE.fullmatch(empno) or not JOBCODE_RE.fullmatch(jobcode) or day is None:
        return None
    return empno.upper(), jobcode.upper(), day


def job_history_page(term, employee, sort, descending, page, status="active", with_status=False, page_size=PAGE_SIZE):
    """One page of job history rows that match the search, the employee and the status tab.

    term finds the employee number, last name or first name anywhere. employee, when
    given, is an exact number: the page then shows that employee's rows only (the
    route sorts them newest first). with_status is True for Admins and Superadmins, who read the tables, so
    deleted rows (and deleted employees' rows) appear under the tabs. Everyone else
    reads the *_active views.

    Each row has empno, lastname, firstname, jobcode, jobdesc, deptcode, deptname,
    effdate, salary and phase: "current" (the job today), "last" (the current row of
    someone who has left), "scheduled" (a date still to come), "earlier", or None for
    a deleted row.
    """
    if not with_status or status not in STATUSES:
        status = "active"
    history = "jobhistory" if with_status else "jobhistory_active"
    people = "employee" if with_status else "employee_active"
    direction = "DESC" if descending else "ASC"
    order = ", ".join(f"{c} {direction}" for c in SORT_COLUMNS.get(sort, SORT_COLUMNS[DEFAULT_SORT]))

    conditions, params = [], []
    if employee:
        conditions.append("h.empno = %s")
        params.append(employee)
    if term:
        pattern = like_pattern(term)
        conditions.append("(e.empno ILIKE %s ESCAPE '!' OR e.lastname ILIKE %s ESCAPE '!' OR e.firstname ILIKE %s ESCAPE '!')")
        params += [pattern, pattern, pattern]
    where = " AND ".join(conditions) or "TRUE"
    base = f"FROM {history} h JOIN {people} e ON e.empno = h.empno WHERE {where}"

    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            counts = None
            if with_status:
                cur.execute(f"SELECT count(*) FILTER (WHERE NOT h.is_deleted), count(*) FILTER (WHERE h.is_deleted), count(*) {base}", params)
                counts = dict(zip(STATUSES, cur.fetchone()))
                total = counts[status]
            else:
                cur.execute(f"SELECT count(*) {base}", params)
                total = cur.fetchone()[0]
            pages, page = page_bounds(total, page, page_size)

            status_columns = ", h.is_deleted, h.stamp" if with_status else ", FALSE, NULL"
            cur.execute(
                f"""WITH active AS (
                        SELECT empno, max(effdate) FILTER (WHERE effdate <= {TODAY_SQL}) AS current_effdate
                          FROM jobhistory WHERE NOT is_deleted GROUP BY empno
                    )
                    SELECT h.empno, e.lastname, e.firstname, h.jobcode, j.jobdesc, h.deptcode, d.deptname,
                           h.effdate, h.salary,
                           CASE WHEN h.is_deleted THEN NULL
                                WHEN h.effdate > {TODAY_SQL} THEN 'scheduled'
                                WHEN h.effdate = a.current_effdate THEN
                                     CASE WHEN e.sepdate <= {TODAY_SQL} THEN 'last' ELSE 'current' END
                                ELSE 'earlier' END
                           {status_columns}
                      FROM {history} h
                      JOIN {people} e ON e.empno = h.empno
                      LEFT JOIN job j ON j.jobcode = h.jobcode
                      LEFT JOIN department d ON d.deptcode = h.deptcode
                      LEFT JOIN active a ON a.empno = h.empno
                     WHERE {STATUS_KEEP[status]} AND {where}
                     ORDER BY {order}, h.effdate DESC, h.jobcode
                     LIMIT %s OFFSET %s""",
                params + [page_size, (page - 1) * page_size],
            )
            rows = []
            for r in cur.fetchall():
                row = {
                    "empno": r[0], "lastname": r[1], "firstname": r[2], "jobcode": r[3], "jobdesc": r[4],
                    "deptcode": r[5], "deptname": r[6], "effdate": r[7], "salary": r[8], "phase": r[9],
                    "is_deleted": r[10], "stamp": r[11],
                }
                if with_status:
                    row["stamp_parts"] = split_stamp(r[11])
                rows.append(row)
    finally:
        conn.close()

    first = (page - 1) * page_size + 1 if rows else 0
    return {
        "rows": rows, "total": total, "page": page, "pages": pages, "first": first,
        "last": first + len(rows) - 1 if rows else 0, "status": status, "counts": counts,
    }


def employee_summary(empno, with_deleted):
    """The employee a history page is about, with their job today, or None if there is
    no such employee (or they are deleted and with_deleted is False)."""
    source = "employee" if with_deleted else "employee_active"
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                f"""SELECT e.empno, e.lastname, e.firstname, e.hiredate, e.sepdate, e.sepdate <= {TODAY_SQL}, e.is_deleted,
                           cj.jobdesc, cj.deptname, cj.jobcode, cj.deptcode
                      FROM {source} e LEFT JOIN LATERAL employee_job_as_of(e.empno) cj ON TRUE
                     WHERE e.empno = %s""",
                (empno,),
            )
            row = cur.fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    return {"empno": row[0], "lastname": row[1], "firstname": row[2], "hiredate": row[3], "sepdate": row[4],
            "has_left": bool(row[5]), "is_deleted": row[6], "jobdesc": row[7], "deptname": row[8],
            "jobcode": row[9], "deptcode": row[10]}


def form_choices():
    """What the Add and Edit lists offer: active employees (with their job and department
    today, which Add starts from), active jobs and active departments."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(f"""SELECT empno, lastname, firstname, sepdate <= {TODAY_SQL}, jobcode, deptcode FROM employee_current_job
                             ORDER BY lower(lastname), lower(firstname), empno""")
            people = [{"code": c, "name": f"{last or ''}, {first or ''}".strip(", "), "left": bool(gone),
                       "jobcode": job or "", "deptcode": dept or ""}
                      for c, last, first, gone, job, dept in cur.fetchall()]
            cur.execute("SELECT jobcode, jobdesc FROM job_active ORDER BY lower(jobdesc), jobcode")
            jobs = [{"code": c, "name": n or c} for c, n in cur.fetchall()]
            cur.execute("SELECT deptcode, deptname FROM department_active ORDER BY lower(deptname), deptcode")
            depts = [{"code": c, "name": n or c} for c, n in cur.fetchall()]
    finally:
        conn.close()
    return people, jobs, depts


def clean_job_history(data, creating, today):
    """Check what the form sent. Returns (values, errors) like clean_customer.

    The employee is only read when adding: a row never moves to another employee.
    The checks that need the database (hire and separation dates, the date and
    job already taken, deleted jobs and departments) are in the write functions.
    """
    values, errors = {}, {}
    if creating:
        raw = data.get("empno")
        empno = raw.strip().upper() if isinstance(raw, str) else ""
        if not empno:
            errors["empno"] = "Choose the employee."
        elif not EMPNO_RE.fullmatch(empno):
            errors["empno"] = "Employee not found."
        else:
            values["empno"] = empno

    for field, pattern, missing in (("jobcode", JOBCODE_RE, "Choose the job."), ("deptcode", DEPTCODE_RE, "Choose the department.")):
        raw = data.get(field)
        code = raw.strip().upper() if isinstance(raw, str) else ""
        if not code:
            errors[field] = missing
        elif not pattern.fullmatch(code):
            errors[field] = "Choose one from the list."
        else:
            values[field] = code

    raw = data.get("effdate")
    if not isinstance(raw, str) or not raw.strip():
        errors["effdate"] = "Effective date is required."
    else:
        day = parse_date(raw)
        latest = today + datetime.timedelta(days=CHANGE_DAYS_AHEAD)
        if day is None:
            errors["effdate"] = f"Enter a real date between {MIN_DATE} and {MAX_DATE}."
        elif day > latest:
            errors["effdate"] = f"A change can be scheduled at most a year ahead (on or before {latest})."
        else:
            values["effdate"] = day

    raw = data.get("salary")
    text = str(raw).strip().replace(",", "") if isinstance(raw, (str, int, float)) and not isinstance(raw, bool) else ""
    if not text:
        errors["salary"] = "Salary is required."
    else:
        try:
            amount = Decimal(text)
        except InvalidOperation:
            amount = None
        if amount is None or not amount.is_finite():
            errors["salary"] = "Enter the salary as a number, for example 35000.00."
        elif amount < 0:
            errors["salary"] = "Salary cannot be negative."
        elif amount.as_tuple().exponent < -2:
            errors["salary"] = "Use at most 2 decimal places."
        elif amount > MAX_SALARY:
            errors["salary"] = "Salary must be 99,999,999.99 or less."
        else:
            values["salary"] = amount.quantize(Decimal("0.01"))
    return values, errors


def get_job_history(empno, jobcode, effdate):
    """One active row, with the employee's name and the job and department names, or None."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """SELECT h.empno, e.lastname, e.firstname, h.jobcode, j.jobdesc, h.deptcode, d.deptname, h.effdate, h.salary
                     FROM jobhistory h
                     JOIN employee e ON e.empno = h.empno AND NOT e.is_deleted
                     LEFT JOIN job j ON j.jobcode = h.jobcode
                     LEFT JOIN department d ON d.deptcode = h.deptcode
                    WHERE h.empno = %s AND h.jobcode = %s AND h.effdate = %s AND NOT h.is_deleted""",
                (empno, jobcode, effdate),
            )
            row = cur.fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    return {"empno": row[0], "name": f"{row[1] or ''}, {row[2] or ''}".strip(", "), "jobcode": row[3], "jobdesc": row[4],
            "deptcode": row[5], "deptname": row[6], "effdate": row[7].isoformat(), "salary": f"{row[8]:.2f}"}


def as_json(empno, values):
    """A row as the API returns it."""
    return {"empno": empno, "jobcode": values["jobcode"], "deptcode": values["deptcode"],
            "effdate": values["effdate"].isoformat(), "salary": f"{values['salary']:.2f}"}


def _lock_employee(cur, empno):
    """Lock the employee, so a job change and an edit of the hire or separation date
    take turns. Returns (problem, hiredate, sepdate)."""
    cur.execute("SELECT is_deleted, hiredate, sepdate FROM employee WHERE empno = %s FOR UPDATE", (empno,))
    row = cur.fetchone()
    if row is None:
        return EMPLOYEE_NOT_FOUND, None, None
    if row[0]:
        return EMPLOYEE_DELETED, row[1], row[2]
    return None, row[1], row[2]


def _check_row(cur, empno, values, hiredate, sepdate, exclude=None):
    """The checks shared by add, edit and restore. exclude is the (jobcode, effdate) of
    the row being changed, which does not count against itself. Returns
    {"result": problem, "detail": ...} or None when the row may be saved."""
    cur.execute("SELECT is_deleted FROM job WHERE jobcode = %s", (values["jobcode"],))
    job = cur.fetchone()
    if job is None or job[0]:
        return {"result": JOB_UNAVAILABLE, "detail": values["jobcode"]}
    cur.execute("SELECT is_deleted FROM department WHERE deptcode = %s", (values["deptcode"],))
    dept = cur.fetchone()
    if dept is None or dept[0]:
        return {"result": DEPT_UNAVAILABLE, "detail": values["deptcode"]}
    if hiredate is not None and values["effdate"] < hiredate:
        return {"result": BEFORE_HIRE, "detail": hiredate}
    if sepdate is not None and values["effdate"] > sepdate:
        return {"result": AFTER_LEAVING, "detail": sepdate}
    ex_job, ex_date = exclude or (None, None)
    cur.execute(
        """SELECT h.jobcode, j.jobdesc FROM jobhistory h LEFT JOIN job j ON j.jobcode = h.jobcode
            WHERE h.empno = %s AND h.effdate = %s AND NOT h.is_deleted
              AND NOT (h.jobcode = %s AND h.effdate = %s)""",
        (empno, values["effdate"], ex_job or "", ex_date or datetime.date(1, 1, 1)),
    )
    taken = cur.fetchone()
    if taken is not None:
        return {"result": DATE_TAKEN, "detail": taken[1] or taken[0]}
    return None


def create_job_history(values, actor_name):
    """Add a row. Returns {"result": ...}: OK, EMPLOYEE_NOT_FOUND, EMPLOYEE_DELETED,
    JOB_UNAVAILABLE, DEPT_UNAVAILABLE, BEFORE_HIRE, AFTER_LEAVING, DATE_TAKEN or
    DELETED_TWIN, with "detail" where it helps the message."""
    empno = values["empno"]
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            problem, hiredate, sepdate = _lock_employee(cur, empno)
            if problem:
                return {"result": problem}
            cur.execute("SELECT is_deleted FROM jobhistory WHERE empno = %s AND jobcode = %s AND effdate = %s",
                        (empno, values["jobcode"], values["effdate"]))
            twin = cur.fetchone()
            if twin is not None and twin[0]:
                return {"result": DELETED_TWIN}
            found = _check_row(cur, empno, values, hiredate, sepdate)
            if found:
                return found
            cur.execute(
                "INSERT INTO jobhistory (empno, jobcode, effdate, salary, deptcode) VALUES (%s, %s, %s, %s, %s)",
                (empno, values["jobcode"], values["effdate"], values["salary"], values["deptcode"]),
            )
            return {"result": OK}
    except errors.UniqueViolation:
        # Saved by someone else at the same moment. The block above has rolled back.
        return {"result": DATE_TAKEN, "detail": None}
    finally:
        conn.close()


def update_job_history(empno, jobcode, effdate, values, actor_name):
    """Change an active row's job, department, date and salary (a correction). Returns
    {"result": ...}: OK, NOT_FOUND, or the problems create_job_history reports."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            problem, hiredate, sepdate = _lock_employee(cur, empno)
            if problem:
                return {"result": NOT_FOUND}
            cur.execute("SELECT deptcode, salary FROM jobhistory WHERE empno = %s AND jobcode = %s AND effdate = %s AND NOT is_deleted",
                        (empno, jobcode, effdate))
            row = cur.fetchone()
            if row is None:
                return {"result": NOT_FOUND}
            if (values["jobcode"], values["effdate"], values["deptcode"], values["salary"]) == (jobcode, effdate, row[0], row[1]):
                return {"result": OK}  # nothing changes: no stamp, no audit entry
            if (values["jobcode"], values["effdate"]) != (jobcode, effdate):
                cur.execute("SELECT 1 FROM jobhistory WHERE empno = %s AND jobcode = %s AND effdate = %s AND is_deleted",
                            (empno, values["jobcode"], values["effdate"]))
                if cur.fetchone() is not None:
                    return {"result": DELETED_TWIN}
            found = _check_row(cur, empno, values, hiredate, sepdate, exclude=(jobcode, effdate))
            if found:
                return found
            cur.execute(
                """UPDATE jobhistory SET jobcode = %s, effdate = %s, deptcode = %s, salary = %s
                    WHERE empno = %s AND jobcode = %s AND effdate = %s AND NOT is_deleted""",
                (values["jobcode"], values["effdate"], values["deptcode"], values["salary"], empno, jobcode, effdate),
            )
            return {"result": OK}
    except errors.UniqueViolation:
        return {"result": DATE_TAKEN, "detail": None}
    finally:
        conn.close()


def set_job_history_deleted(empno, jobcode, effdate, deleted, actor_name):
    """Soft-delete (deleted=True) or restore (deleted=False) one row. Returns
    {"result": ...}: OK, NOT_FOUND, ALREADY_DELETED, ALREADY_ACTIVE, and for a
    restore EMPLOYEE_DELETED or the problems of _check_row (the date is now taken,
    the job or department was deleted, the hire or separation date moved)."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            problem, hiredate, sepdate = _lock_employee(cur, empno)
            if problem == EMPLOYEE_NOT_FOUND:
                return {"result": NOT_FOUND}
            cur.execute("SELECT is_deleted, deptcode FROM jobhistory WHERE empno = %s AND jobcode = %s AND effdate = %s",
                        (empno, jobcode, effdate))
            row = cur.fetchone()
            if row is None:
                return {"result": NOT_FOUND}
            if row[0] == deleted:
                return {"result": ALREADY_DELETED if deleted else ALREADY_ACTIVE}
            if not deleted:
                if problem == EMPLOYEE_DELETED:
                    return {"result": EMPLOYEE_DELETED}
                found = _check_row(cur, empno, {"jobcode": jobcode, "deptcode": row[1], "effdate": effdate},
                                   hiredate, sepdate, exclude=(jobcode, effdate))
                if found:
                    return found
            cur.execute("UPDATE jobhistory SET is_deleted = %s WHERE empno = %s AND jobcode = %s AND effdate = %s",
                        (deleted, empno, jobcode, effdate))
            return {"result": OK, "deleted": deleted}
    except errors.UniqueViolation:
        return {"result": DATE_TAKEN, "detail": None}
    finally:
        conn.close()


def describe_change(previous, record):
    """What a record changed compared with the one before it: "First job", "Job change",
    "Transfer" (same job, another department), "Job and department change", "Salary
    change", or "No change". Neutral words: a new job may be a promotion or not."""
    if previous is None:
        return "First job"
    new_job = record["jobcode"] != previous["jobcode"]
    new_dept = record["deptcode"] != previous["deptcode"]
    if new_job and new_dept:
        return "Job and department change"
    if new_job:
        return "Job change"
    if new_dept:
        return "Transfer"
    return "Salary change" if record["salary"] != previous["salary"] else "No change"


def salary_change(previous, record):
    """"+24.2%" or "-5.0%" against the record before, or "" when there is nothing to compare."""
    if previous is None or not previous["salary"] or record["salary"] == previous["salary"]:
        return ""
    percent = (record["salary"] - previous["salary"]) * 100 / previous["salary"]
    return f"{percent:+.1f}%"


def job_timeline(empno, today, sepdate):
    """One employee's active job records for the profile (S3-DEV-07), newest first.

    Holds salaries, so only call it for someone with View Job History. Each record has
    the job, department, salary and effective date, plus:
      phase    "scheduled", "current", "last" (the current record of someone who has
               left) or "earlier"
      end      the last day it applied (the day before the next record, or the separation
               date), or None while it still applies with nothing after it
      span     how long it applied, or has applied so far ("5 months")
      change   what it changed (describe_change) and salary_change against the one before
    """
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """SELECT h.effdate, h.jobcode, j.jobdesc, h.deptcode, d.deptname, h.salary
                     FROM jobhistory h
                     LEFT JOIN job j ON j.jobcode = h.jobcode
                     LEFT JOIN department d ON d.deptcode = h.deptcode
                    WHERE h.empno = %s AND NOT h.is_deleted
                    ORDER BY h.effdate, h.jobcode""",
                (empno,),
            )
            rows = [{"effdate": r[0], "jobcode": r[1], "jobdesc": r[2], "deptcode": r[3], "deptname": r[4], "salary": r[5]}
                    for r in cur.fetchall()]
    finally:
        conn.close()

    has_left = sepdate is not None and sepdate <= today
    started = [r for r in rows if r["effdate"] <= today]
    current = started[-1] if started else None
    for i, record in enumerate(rows):
        previous = rows[i - 1] if i else None
        following = rows[i + 1] if i + 1 < len(rows) else None
        if record["effdate"] > today:
            record["phase"] = "scheduled"
        elif record is current:
            record["phase"] = "last" if has_left else "current"
        else:
            record["phase"] = "earlier"
        if following is not None:
            record["end"] = following["effdate"] - datetime.timedelta(days=1)
        elif sepdate is not None and sepdate >= record["effdate"]:
            record["end"] = sepdate
        else:
            record["end"] = None
        # How long: to the end, or to today for what still applies
        until = today if record["end"] is None or record["end"] >= today else record["end"] + datetime.timedelta(days=1)
        if record["phase"] in ("last", "earlier") and record["end"] is not None:
            until = record["end"] + datetime.timedelta(days=1)
        record["span"] = "" if record["phase"] == "scheduled" else span_text(record["effdate"], until)
        record["starts_in"] = (record["effdate"] - today).days if record["phase"] == "scheduled" else None
        record["change"] = describe_change(previous, record)
        record["salary_change"] = salary_change(previous, record)
    return list(reversed(rows))
