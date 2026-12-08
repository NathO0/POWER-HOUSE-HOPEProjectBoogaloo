import re

from psycopg2 import errors

from app.db import get_connection

PAGE_SIZE = 25
MAX_SEARCH = 100
DEFAULT_SORT = "custno"

# The sizes of the customer columns, and the pay terms the table accepts (its
# pay_ck rule). Keep these in step with the database: when S2-DBA-03 changes the
# rule, change PAY_TERMS too. The database is the last line of defence either way.
MAX_CUSTNO = 5
MAX_NAME = 20
MAX_ADDRESS = 50
PAY_TERMS = ("COD", "30D", "45D")
CUSTNO_RE = re.compile(r"[A-Za-z0-9]{1,5}")
CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")

# What create_customer, update_customer, delete_customer and restore_customer report
OK = "ok"
NOT_FOUND = "not_found"
DUPLICATE = "duplicate"
DELETED_DUPLICATE = "deleted_duplicate"  # the number belongs to a deleted customer
ALREADY_DELETED = "already_deleted"
ALREADY_ACTIVE = "already_active"
HAS_SALES = "has_sales"  # the database refused the delete: the customer still has active sales

# What each sort key orders by. Only these fixed pieces are ever put into the
# SQL text, never anything taken from the request.
SORT_COLUMNS = {
    "custno": "custno",
    "custname": "lower(custname)",
    "payterm": "payterm",
}

# Deleted customers (guide 3.3). Admins and Superadmins read the customer table,
# so deleted rows appear under the Active / Inactive / All tabs with their Status
# and Stamp. Everyone else reads customer_active and never sees a deleted row,
# its is_deleted flag or its stamp.
SEE_DELETED_ROLES = ("admin", "superadmin")
STATUSES = ("active", "inactive", "all")
ADMIN_DEFAULT_STATUS = "all"

# Where each tab reads from, and which of those rows it keeps. Only these fixed
# pieces are ever put into the SQL text.
STATUS_SOURCES = {
    "active": ("customer_active", "TRUE"),
    "inactive": ("customer", "is_deleted"),
    "all": ("customer", "TRUE"),
}


STAMP_RE = re.compile(r"^(ADD|EDIT|DELETE|RESTORE) (.+) (\d{4}-\d{2}-\d{2} \d{1,2}:\d{2} [AP]M)$")


def split_stamp(stamp):
    """Split a stamp such as  DELETE ana@hope.com 2026-12-08 10:48 AM  into its
    action, who and when, so the screen can show it on short lines. Returns None
    for anything shaped differently, and the screen then shows the stamp as it is."""
    match = STAMP_RE.match(stamp or "")
    if match is None:
        return None
    action, by, at = match.groups()
    return {"action": action, "by": by, "at": at}


def like_pattern(term):
    """A pattern for  LIKE ... ESCAPE '!'  that finds the term anywhere in a value.

    The characters % _ and ! in the term are taken literally, so searching for
    "50%" does not match everything.
    """
    escaped = term.replace("!", "!!").replace("%", "!%").replace("_", "!_")
    return f"%{escaped}%"


def customer_page(term, payterm, sort, descending, page, status="active", with_status=False, page_size=PAGE_SIZE):
    """One page of the customers that match the search, the pay-terms filter and the status tab.

    status is "active", "inactive" or "all". with_status is True only for the
    roles in SEE_DELETED_ROLES: it adds is_deleted and stamp to each row and the
    number of matches on each tab. Without it only "active" is used, and the
    rows come from customer_active alone.

    Returns a dict with rows, total (all matches on this tab), page and pages
    (the page number is kept inside the real range), first and last (row numbers
    shown), pay_terms (every pay term in use, for the filter list), payterm (the
    filter that was applied. It is ignored if it is not one of pay_terms), status
    (the tab that was used) and counts (matches per tab, or None without with_status).
    """
    if not with_status or status not in STATUS_SOURCES:
        status = "active"
    source, keep = STATUS_SOURCES[status]
    order = SORT_COLUMNS.get(sort, SORT_COLUMNS[DEFAULT_SORT])
    direction = "DESC" if descending else "ASC"
    columns = "custno, custname, address, payterm" + (", is_deleted, stamp" if with_status else "")

    conn = get_connection()
    try:
        # One connection and one transaction for all the queries
        with conn, conn.cursor() as cur:
            terms_source = "customer" if with_status else "customer_active"
            cur.execute(f"SELECT DISTINCT payterm FROM {terms_source} WHERE payterm IS NOT NULL ORDER BY payterm")
            pay_terms = [r[0] for r in cur.fetchall()]
            applied = payterm if payterm in pay_terms else None

            # The search and the pay-terms filter are the same on every tab
            conditions, params = [], []
            if term:
                pattern = like_pattern(term)
                conditions.append(
                    "(custno ILIKE %s ESCAPE '!' OR custname ILIKE %s ESCAPE '!' OR address ILIKE %s ESCAPE '!')"
                )
                params += [pattern, pattern, pattern]
            if applied:
                conditions.append("payterm = %s")
                params.append(applied)
            where = " AND ".join(conditions) or "TRUE"

            counts = None
            if with_status:
                cur.execute(
                    f"""SELECT count(*) FILTER (WHERE NOT is_deleted), count(*) FILTER (WHERE is_deleted), count(*)
                          FROM customer
                         WHERE {where}""",
                    params,
                )
                counts = dict(zip(STATUSES, cur.fetchone()))
                total = counts[status]
            else:
                cur.execute(f"SELECT count(*) FROM customer_active WHERE {where}", params)
                total = cur.fetchone()[0]
            pages = max(1, -(-total // page_size))
            page = min(max(page, 1), pages)

            cur.execute(
                f"""SELECT {columns}
                      FROM {source}
                     WHERE {keep} AND {where}
                     ORDER BY {order} {direction}, custno ASC
                     LIMIT %s OFFSET %s""",
                params + [page_size, (page - 1) * page_size],
            )
            rows = []
            for r in cur.fetchall():
                row = {"custno": r[0], "custname": r[1], "address": r[2], "payterm": r[3]}
                if with_status:
                    row["is_deleted"] = r[4]
                    row["stamp"] = r[5]
                    row["stamp_parts"] = split_stamp(r[5])
                rows.append(row)
    finally:
        conn.close()

    first = (page - 1) * page_size + 1 if rows else 0
    return {
        "rows": rows,
        "total": total,
        "page": page,
        "pages": pages,
        "first": first,
        "last": first + len(rows) - 1 if rows else 0,
        "pay_terms": pay_terms,
        "payterm": applied,
        "status": status,
        "counts": counts,
    }


def clean_customer(data, creating):
    """Check what the form sent.

    Returns (values, errors). values holds the cleaned fields and errors maps a
    field name to a message, so the form can show each message next to its box.
    The customer number is only read when creating: it is the primary key and
    never changes. Anything else in the request is ignored.
    """
    values, errors = {}, {}

    def text(field, label, limit):
        raw = data.get(field)
        value = raw.strip() if isinstance(raw, str) else ""
        if not value:
            errors[field] = f"{label} is required."
        elif CONTROL_CHARS.search(value):
            errors[field] = f"{label} contains characters that are not allowed."
        elif len(value) > limit:
            errors[field] = f"{label} must be {limit} characters or fewer."
        else:
            values[field] = value

    if creating:
        raw = data.get("custno")
        custno = raw.strip().upper() if isinstance(raw, str) else ""
        if not custno:
            errors["custno"] = "Customer number is required."
        elif not CUSTNO_RE.fullmatch(custno):
            errors["custno"] = f"Use 1 to {MAX_CUSTNO} letters or digits."
        else:
            values["custno"] = custno

    text("custname", "Name", MAX_NAME)
    text("address", "Address", MAX_ADDRESS)

    raw = data.get("payterm")
    term = raw.strip().upper() if isinstance(raw, str) else ""
    if not term:
        errors["payterm"] = "Choose the pay terms."
    elif term not in PAY_TERMS:
        errors["payterm"] = "Pay terms must be " + ", ".join(PAY_TERMS[:-1]) + " or " + PAY_TERMS[-1] + "."
    else:
        values["payterm"] = term
    return values, errors


def get_customer(custno):
    """One active customer, or None."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                "SELECT custno, custname, address, payterm FROM customer_active WHERE custno = %s",
                (custno,),
            )
            row = cur.fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    return {"custno": row[0], "custname": row[1], "address": row[2], "payterm": row[3]}


def create_customer(custno, custname, address, payterm, actor_name):
    """Add a customer. Returns OK, DUPLICATE or DELETED_DUPLICATE.

    The number counts as taken whatever its case, and also when it belongs to a
    deleted customer (restoring is a separate action). The database triggers on
    the customer table fill in the stamp and write the audit_log entry, using the
    name given to app.username.
    """
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            cur.execute("SELECT is_deleted FROM customer WHERE upper(custno) = upper(%s)", (custno,))
            existing = cur.fetchone()
            if existing is not None:
                return DELETED_DUPLICATE if existing[0] else DUPLICATE
            cur.execute(
                """INSERT INTO customer (custno, custname, address, payterm)
                   VALUES (%s, %s, %s, %s)
                   ON CONFLICT (custno) DO NOTHING
                   RETURNING custno""",
                (custno, custname, address, payterm),
            )
            # No row back means someone saved the same number a moment ago
            return OK if cur.fetchone() is not None else DUPLICATE
    finally:
        conn.close()


def update_customer(custno, custname, address, payterm, actor_name):
    """Change an active customer's name, address and pay terms. Returns OK or NOT_FOUND."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            cur.execute(
                """UPDATE customer
                      SET custname = %s, address = %s, payterm = %s
                    WHERE custno = %s AND NOT is_deleted""",
                (custname, address, payterm, custno),
            )
            return OK if cur.rowcount == 1 else NOT_FOUND
    finally:
        conn.close()


def set_customer_deleted(custno, deleted, actor_name):
    """Soft-delete (deleted=True) or restore (deleted=False) one customer.

    Returns {"result": OK}, {"result": NOT_FOUND}, {"result": ALREADY_DELETED} or
    {"result": ALREADY_ACTIVE} when there is nothing to change, or, for a delete,
    {"result": HAS_SALES, "detail": ...} when the customer still has active sales.

    The database decides about the sales (S2-DBA-04): its trigger refuses the
    delete with error code 23503 and the constraint name has_active_children, and
    its DETAIL says how many sales are in the way. Both are checked, because 23503
    is also the code of an ordinary foreign key error. Restoring is never refused.
    The triggers on the customer table write the DELETE or RESTORE stamp and the
    audit_log entry, using the name given to app.username.
    """
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            # Lock the row, so two people clicking at once take turns
            cur.execute("SELECT is_deleted FROM customer WHERE custno = %s FOR UPDATE", (custno,))
            row = cur.fetchone()
            if row is None:
                return {"result": NOT_FOUND}
            if row[0] == deleted:
                return {"result": ALREADY_DELETED if deleted else ALREADY_ACTIVE}
            cur.execute("UPDATE customer SET is_deleted = %s WHERE custno = %s", (deleted, custno))
            return {"result": OK}
    except errors.ForeignKeyViolation as error:
        # The block above has already rolled the transaction back
        if not deleted or error.diag.constraint_name != "has_active_children":
            raise
        return {"result": HAS_SALES, "detail": error.diag.message_detail or ""}
    finally:
        conn.close()
