"""Departments (S3-DEV-01): the department table, part of the Human Resources module."""
import re

from app.db import get_connection
from app.listing import STATUS_CONDITIONS, STATUSES, TODAY_SQL, clean_text, like_pattern, page_bounds, split_stamp
from app.records import set_record_deleted

PAGE_SIZE = 25
MAX_SEARCH = 100
DEFAULT_SORT = "deptcode"

# The sizes of the department columns (deptCode VARCHAR(3), deptName VARCHAR(20))
MAX_DEPTCODE = 3
MAX_DEPTNAME = 20
DEPTCODE_RE = re.compile(r"[A-Za-z0-9]{1,3}")

# The right behind each action (S1-DBA-05 catalogue). The buttons and the server
# checks both read this table, so they cannot disagree.
RIGHTS = {"add": "hr.deptAdd", "edit": "hr.deptEdit", "delete": "hr.deptDelete"}
DELETE_RIGHT_NAME = "Delete Department"

# What create_department and update_department report
OK = "ok"
NOT_FOUND = "not_found"
DUPLICATE = "duplicate"
DELETED_DUPLICATE = "deleted_duplicate"  # the code belongs to a deleted department

# What each sort key orders by. Only these fixed pieces go into the SQL text.
SORT_COLUMNS = {
    "deptcode": "d.deptcode",
    "deptname": "lower(d.deptname)",
    "employees": "employees",
}

# Which rows each tab keeps (the table is named d in the queries)
STATUS_KEEP = {key: condition.replace("is_deleted", "d.is_deleted") for key, condition in STATUS_CONDITIONS.items()}

# How many people work in each department today: active employee records whose
# current job (S3-DBA-01, employee_current_job) is in it, leaving out anyone whose
# separation date has passed. Leaving is not the same as a deleted record (guide 2.3).
EMPLOYEES_TODAY = f"""
    SELECT deptcode, count(*) AS n
      FROM employee_current_job
     WHERE deptcode IS NOT NULL AND (sepdate IS NULL OR sepdate > {TODAY_SQL})
     GROUP BY deptcode"""

# Job history rows that use each department. While any is active, the database
# refuses to delete the department (S3-DBA-04).
JOB_HISTORY_ROWS = """
    SELECT deptcode, count(*) AS n FROM jobhistory WHERE NOT is_deleted GROUP BY deptcode"""


def department_page(term, sort, descending, page, status="active", with_status=False, page_size=PAGE_SIZE):
    """One page of departments that match the search and the status tab.

    The search finds the term anywhere in the code or name, ignoring case.
    with_status is True only for Admins and Superadmins: they read the department
    table, so deleted departments appear under the tabs with their Status and
    Stamp. Everyone else reads department_active.

    Each row has deptcode, deptname, employees (working in it today) and
    job_history (active job history rows that use it). Returns the same dict
    shape as the other list pages.
    """
    if not with_status or status not in STATUSES:
        status = "active"
    source = "department" if with_status else "department_active"
    keep = STATUS_KEEP[status] if with_status else "TRUE"
    order = SORT_COLUMNS.get(sort, SORT_COLUMNS[DEFAULT_SORT])
    direction = "DESC" if descending else "ASC"

    conditions, params = [], []
    if term:
        pattern = like_pattern(term)
        conditions.append("(d.deptcode ILIKE %s ESCAPE '!' OR d.deptname ILIKE %s ESCAPE '!')")
        params += [pattern, pattern]
    where = " AND ".join(conditions) or "TRUE"

    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            counts = None
            if with_status:
                cur.execute(
                    f"""SELECT count(*) FILTER (WHERE NOT d.is_deleted), count(*) FILTER (WHERE d.is_deleted), count(*)
                          FROM department d WHERE {where}""",
                    params,
                )
                counts = dict(zip(STATUSES, cur.fetchone()))
                total = counts[status]
            else:
                cur.execute(f"SELECT count(*) FROM department_active d WHERE {where}", params)
                total = cur.fetchone()[0]
            pages, page = page_bounds(total, page, page_size)

            status_columns = ", d.is_deleted, d.stamp" if with_status else ", FALSE, NULL"
            cur.execute(
                f"""WITH e AS ({EMPLOYEES_TODAY}), j AS ({JOB_HISTORY_ROWS})
                    SELECT d.deptcode, d.deptname, coalesce(e.n, 0) AS employees, coalesce(j.n, 0) AS job_history
                           {status_columns}
                      FROM {source} d
                      LEFT JOIN e ON e.deptcode = d.deptcode
                      LEFT JOIN j ON j.deptcode = d.deptcode
                     WHERE {keep} AND {where}
                     ORDER BY {order} {direction} NULLS LAST, d.deptcode ASC
                     LIMIT %s OFFSET %s""",
                params + [page_size, (page - 1) * page_size],
            )
            rows = []
            for r in cur.fetchall():
                row = {"deptcode": r[0], "deptname": r[1], "employees": r[2], "job_history": r[3],
                       "is_deleted": r[4], "stamp": r[5]}
                if with_status:
                    row["stamp_parts"] = split_stamp(r[5])
                rows.append(row)
    finally:
        conn.close()

    first = (page - 1) * page_size + 1 if rows else 0
    return {
        "rows": rows, "total": total, "page": page, "pages": pages, "first": first,
        "last": first + len(rows) - 1 if rows else 0, "status": status, "counts": counts,
    }


def clean_department(data, creating):
    """Check what the form sent. Returns (values, errors) like clean_customer.

    The code is only read when adding: it is the primary key, and job history
    rows point to it, so it never changes.
    """
    values, errors = {}, {}
    if creating:
        raw = data.get("deptcode")
        code = raw.strip().upper() if isinstance(raw, str) else ""
        if not code:
            errors["deptcode"] = "Department code is required."
        elif not DEPTCODE_RE.fullmatch(code):
            errors["deptcode"] = f"Use 1 to {MAX_DEPTCODE} letters or digits."
        else:
            values["deptcode"] = code
    value, error = clean_text(data.get("deptname"), "Name", MAX_DEPTNAME)
    if error:
        errors["deptname"] = error
    else:
        values["deptname"] = value
    return values, errors


def get_department(deptcode):
    """One active department, or None."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT deptcode, deptname FROM department_active WHERE deptcode = %s", (deptcode,))
            row = cur.fetchone()
    finally:
        conn.close()
    return None if row is None else {"deptcode": row[0], "deptname": row[1]}


def create_department(deptcode, deptname, actor_name):
    """Add a department. Returns OK, DUPLICATE or DELETED_DUPLICATE. The code counts
    as taken whatever its case, and also when it belongs to a deleted department."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            cur.execute("SELECT is_deleted FROM department WHERE upper(deptcode) = upper(%s)", (deptcode,))
            existing = cur.fetchone()
            if existing is not None:
                return DELETED_DUPLICATE if existing[0] else DUPLICATE
            cur.execute(
                """INSERT INTO department (deptcode, deptname) VALUES (%s, %s)
                   ON CONFLICT (deptcode) DO NOTHING RETURNING deptcode""",
                (deptcode, deptname),
            )
            return OK if cur.fetchone() is not None else DUPLICATE
    finally:
        conn.close()


def update_department(deptcode, deptname, actor_name):
    """Rename an active department. Returns OK or NOT_FOUND."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            cur.execute(
                "UPDATE department SET deptname = %s WHERE deptcode = %s AND NOT is_deleted",
                (deptname, deptcode),
            )
            return OK if cur.rowcount == 1 else NOT_FOUND
    finally:
        conn.close()


def set_department_deleted(deptcode, deleted, actor_name):
    """Soft-delete or restore one department (see set_record_deleted in app/records.py).
    The database refuses to delete a department while active job history rows use it,
    and its reason ("7 active job history row(s) still use this department.") comes
    back in "detail"."""
    return set_record_deleted("department", deptcode, deleted, actor_name)
