"""Employees (S3-DEV-03): the employee list, part of the Human Resources module.

The list shows each employee's department and job TODAY, read from the database
(S3-DBA-01), never worked out here: Users read the employee_current_job view, and
Admins read the employee table with employee_job_as_of(), so deleted employees
can appear under their tabs too.

There is no salary here on purpose. Salary belongs to the job history and is
shown only with the View Job History right (S3-DEV-08).
"""
from app.db import get_connection
from app.listing import STATUSES, TODAY_SQL, like_pattern, page_bounds, split_stamp

PAGE_SIZE = 25
MAX_SEARCH = 100
DEFAULT_SORT = "name"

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
