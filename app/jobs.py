"""Jobs (S3-DEV-02): the job table, part of the Human Resources module. Built the same way as
departments (app/departments.py)."""
import re

from app.db import get_connection
from app.listing import STATUS_CONDITIONS, STATUSES, TODAY_SQL, clean_text, like_pattern, page_bounds, split_stamp
from app.records import set_record_deleted

PAGE_SIZE = 25
MAX_SEARCH = 100
DEFAULT_SORT = "jobcode"

# The sizes of the job columns (jobCode VARCHAR(4), jobDesc VARCHAR(20))
MAX_JOBCODE = 4
MAX_JOBDESC = 20
JOBCODE_RE = re.compile(r"[A-Za-z0-9]{1,4}")

# The right behind each action (S1-DBA-05 catalogue). The buttons and the server
# checks both read this table, so they cannot disagree.
RIGHTS = {"add": "hr.jobAdd", "edit": "hr.jobEdit", "delete": "hr.jobDelete"}
DELETE_RIGHT_NAME = "Delete Job"

# What create_job and update_job report
OK = "ok"
NOT_FOUND = "not_found"
DUPLICATE = "duplicate"
DELETED_DUPLICATE = "deleted_duplicate"  # the code belongs to a deleted job

# What each sort key orders by. Only these fixed pieces go into the SQL text.
SORT_COLUMNS = {
    "jobcode": "d.jobcode",
    "jobdesc": "lower(d.jobdesc)",
    "employees": "employees",
}

# Which rows each tab keeps (the table is named d in the queries)
STATUS_KEEP = {key: condition.replace("is_deleted", "d.is_deleted") for key, condition in STATUS_CONDITIONS.items()}

# How many people hold each job today: active employee records whose current job
# (S3-DBA-01, employee_current_job) it is, leaving out anyone whose separation date
# has passed. Leaving is not the same as a deleted record (guide 2.3).
EMPLOYEES_TODAY = f"""
    SELECT jobcode, count(*) AS n
      FROM employee_current_job
     WHERE jobcode IS NOT NULL AND (sepdate IS NULL OR sepdate > {TODAY_SQL})
     GROUP BY jobcode"""

# Job history rows that use each job. While any is active, the database refuses
# to delete the job (S3-DBA-04).
JOB_HISTORY_ROWS = """
    SELECT jobcode, count(*) AS n FROM jobhistory WHERE NOT is_deleted GROUP BY jobcode"""


def job_page(term, sort, descending, page, status="active", with_status=False, page_size=PAGE_SIZE):
    """One page of jobs that match the search and the status tab.

    The search finds the term anywhere in the code or title, ignoring case.
    with_status is True only for Admins and Superadmins: they read the job table,
    so deleted jobs appear under the tabs with their Status and Stamp. Everyone
    else reads job_active.

    Each row has jobcode, jobdesc, employees (holding it today) and job_history
    (active job history rows that use it). Returns the same dict shape as the
    other list pages.
    """
    if not with_status or status not in STATUSES:
        status = "active"
    source = "job" if with_status else "job_active"
    keep = STATUS_KEEP[status] if with_status else "TRUE"
    order = SORT_COLUMNS.get(sort, SORT_COLUMNS[DEFAULT_SORT])
    direction = "DESC" if descending else "ASC"

    conditions, params = [], []
    if term:
        pattern = like_pattern(term)
        conditions.append("(d.jobcode ILIKE %s ESCAPE '!' OR d.jobdesc ILIKE %s ESCAPE '!')")
        params += [pattern, pattern]
    where = " AND ".join(conditions) or "TRUE"

    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            counts = None
            if with_status:
                cur.execute(
                    f"""SELECT count(*) FILTER (WHERE NOT d.is_deleted), count(*) FILTER (WHERE d.is_deleted), count(*)
                          FROM job d WHERE {where}""",
                    params,
                )
                counts = dict(zip(STATUSES, cur.fetchone()))
                total = counts[status]
            else:
                cur.execute(f"SELECT count(*) FROM job_active d WHERE {where}", params)
                total = cur.fetchone()[0]
            pages, page = page_bounds(total, page, page_size)

            status_columns = ", d.is_deleted, d.stamp" if with_status else ", FALSE, NULL"
            cur.execute(
                f"""WITH e AS ({EMPLOYEES_TODAY}), j AS ({JOB_HISTORY_ROWS})
                    SELECT d.jobcode, d.jobdesc, coalesce(e.n, 0) AS employees, coalesce(j.n, 0) AS job_history
                           {status_columns}
                      FROM {source} d
                      LEFT JOIN e ON e.jobcode = d.jobcode
                      LEFT JOIN j ON j.jobcode = d.jobcode
                     WHERE {keep} AND {where}
                     ORDER BY {order} {direction} NULLS LAST, d.jobcode ASC
                     LIMIT %s OFFSET %s""",
                params + [page_size, (page - 1) * page_size],
            )
            rows = []
            for r in cur.fetchall():
                row = {"jobcode": r[0], "jobdesc": r[1], "employees": r[2], "job_history": r[3],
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


def clean_job(data, creating):
    """Check what the form sent. Returns (values, errors) like clean_customer.

    The code is only read when adding: it is the primary key, and job history
    rows point to it, so it never changes.
    """
    values, errors = {}, {}
    if creating:
        raw = data.get("jobcode")
        code = raw.strip().upper() if isinstance(raw, str) else ""
        if not code:
            errors["jobcode"] = "Job code is required."
        elif not JOBCODE_RE.fullmatch(code):
            errors["jobcode"] = f"Use 1 to {MAX_JOBCODE} letters or digits."
        else:
            values["jobcode"] = code
    value, error = clean_text(data.get("jobdesc"), "Title", MAX_JOBDESC)
    if error:
        errors["jobdesc"] = error
    else:
        values["jobdesc"] = value
    return values, errors


def get_job(jobcode):
    """One active job, or None."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT jobcode, jobdesc FROM job_active WHERE jobcode = %s", (jobcode,))
            row = cur.fetchone()
    finally:
        conn.close()
    return None if row is None else {"jobcode": row[0], "jobdesc": row[1]}


def create_job(jobcode, jobdesc, actor_name):
    """Add a job. Returns OK, DUPLICATE or DELETED_DUPLICATE. The code counts as
    taken whatever its case, and also when it belongs to a deleted job."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            cur.execute("SELECT is_deleted FROM job WHERE upper(jobcode) = upper(%s)", (jobcode,))
            existing = cur.fetchone()
            if existing is not None:
                return DELETED_DUPLICATE if existing[0] else DUPLICATE
            cur.execute(
                """INSERT INTO job (jobcode, jobdesc) VALUES (%s, %s)
                   ON CONFLICT (jobcode) DO NOTHING RETURNING jobcode""",
                (jobcode, jobdesc),
            )
            return OK if cur.fetchone() is not None else DUPLICATE
    finally:
        conn.close()


def update_job(jobcode, jobdesc, actor_name):
    """Change an active job's title. Returns OK or NOT_FOUND."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            cur.execute(
                "UPDATE job SET jobdesc = %s WHERE jobcode = %s AND NOT is_deleted",
                (jobdesc, jobcode),
            )
            return OK if cur.rowcount == 1 else NOT_FOUND
    finally:
        conn.close()


def set_job_deleted(jobcode, deleted, actor_name):
    """Soft-delete or restore one job (see set_record_deleted in app/records.py).
    The database refuses to delete a job while active job history rows use it, and
    its reason ("13 active job history row(s) still use this job.") comes back in
    "detail"."""
    return set_record_deleted("job", jobcode, deleted, actor_name)
