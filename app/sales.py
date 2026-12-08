"""Sales (S4-DEV-01): the sales list and the New Sale header. Since S4-DEV-06 the list also
shows what each sale still owes, from the DB Admin's sales_balances view (S4-DBA-02).

A sale is a header (transaction number, date, customer, salesperson) with line
items (S4-DEV-02). Its amounts are never stored: the DB Admin's sales_totals and
salesdetail_amounts views (S4-DBA-01) price every line with price_as_of() on the
sale's date, so every screen and report agrees.

New sales are numbered automatically: TR followed by six digits, one more than
the highest number used so far, deleted sales included (the number stays
taken). Two people saving at the same moment take turns, so they never get the
same number.
"""
import re

from psycopg2 import errors

from app.db import get_connection
from app.listing import MAX_DATE, MIN_DATE, STATUSES, like_pattern, page_bounds, parse_date, split_stamp

PAGE_SIZE = 25
MAX_SEARCH = 100
DEFAULT_SORT = "salesdate"

# transNo VARCHAR(8). The sample data and every new sale use TR + 6 digits.
TRANSNO_RE = re.compile(r"[A-Za-z0-9]{1,8}")
NUMBER_PREFIX = "TR"
NUMBER_DIGITS = 6
AUTO_NUMBER_SQL = f"^{NUMBER_PREFIX}[0-9]{{{NUMBER_DIGITS}}}$"
# Any fixed number serves as the lock key, as long as nothing else uses it
NUMBERING_LOCK = 4_001_001

# The right behind each action (S1-DBA-05 catalogue). The buttons and the server
# checks both read this table, so they cannot disagree. Delete Sale also restores
# (with an Admin or Superadmin role), since S4-DEV-07. Edit Sale has no screen of
# its own: it records payments (app/payments.py).
RIGHTS = {"add": "sales.add", "delete": "sales.delete"}
DELETE_RIGHT_NAME = "Delete Sale"

# What create_sale reports
OK = "ok"
CUSTOMER_UNAVAILABLE = "customer_unavailable"    # no such customer, or deleted
SALESPERSON_UNAVAILABLE = "salesperson_unavailable"  # no such employee, or deleted
NOT_HIRED_YET = "not_hired_yet"                  # detail: the hire date
ALREADY_LEFT = "already_left"                    # detail: the separation date
NUMBERS_USED_UP = "numbers_used_up"              # TR999999 is taken
# What set_sale_deleted reports (S4-DEV-07)
NOT_FOUND = "not_found"
ALREADY_DELETED = "already_deleted"
ALREADY_ACTIVE = "already_active"
HAS_CHILDREN = "has_children"                    # detail: the database's DETAIL (lines and payments)
CUSTOMER_DELETED = "customer_deleted"            # detail: the customer number

# What each sort key orders by, in order. Only these fixed pieces go into the SQL.
SORT_COLUMNS = {
    "salesdate": ["x.salesdate", "x.transno"],
    "transno": ["x.transno"],
    "customer": ["lower(x.custname)", "x.salesdate", "x.transno"],
    "salesperson": ["lower(x.salesperson_name)", "x.salesdate", "x.transno"],
    "total": ["x.total_amount", "x.transno"],
    "balance": ["x.balance", "x.salesdate", "x.transno"],
}
# Dates and amounts read newest or largest first unless asked otherwise
DESCENDING_FIRST = {"salesdate", "total", "balance"}

# The Payment filter (S4-DEV-06): what each choice keeps, on the view's payment_status and
# balance. Only these fixed pieces go into the SQL.
PAYMENT_FILTERS = {
    "owing": ("Still owing", "x.balance > 0"),
    "unpaid": ("Unpaid", "x.payment_status = 'Unpaid'"),
    "partial": ("Partly paid", "x.payment_status = 'Partial'"),
    "paid": ("Paid", "x.payment_status = 'Paid'"),
    "none": ("No items", "x.payment_status = 'No Lines'"),
}
CUSTNO_RE = re.compile(r"[A-Za-z0-9]{1,5}")

# Users read the DB Admin's view of active sales with what each has been paid and still owes
# (sales_balances, built on sales_totals). Admins read the sales table, so deleted sales appear
# under their tabs; a deleted sale has no total or balance (its lines no longer count).
USER_SOURCE = """(SELECT transno, salesdate, custno, custname, empno, salesperson_name, line_count, total_amount,
                         amount_paid, balance, payment_status, FALSE AS is_deleted, NULL::varchar AS stamp
                    FROM sales_balances) x"""
ADMIN_SOURCE = """(SELECT s.transno, s.salesdate, s.custno, c.custname, s.empno,
                          TRIM(COALESCE(e.firstname, '') || ' ' || COALESCE(e.lastname, '')) AS salesperson_name,
                          b.line_count, b.total_amount, b.amount_paid, b.balance, b.payment_status, s.is_deleted, s.stamp
                     FROM sales s
                     LEFT JOIN customer c ON c.custno = s.custno
                     LEFT JOIN employee e ON e.empno = s.empno
                     LEFT JOIN sales_balances b ON b.transno = s.transno) x"""
STATUS_KEEP = {"active": "NOT x.is_deleted", "inactive": "x.is_deleted", "all": "TRUE"}


def amount_text(amount):
    """688935.47 as "688,935.47", or a dash when there is none."""
    return "—" if amount is None else f"{amount:,.2f}"


def sale_page(term, date_from, date_to, sort, descending, page, status="active", with_status=False, page_size=PAGE_SIZE,
              payment=None, custno=None):
    """One page of sales that match the search, the dates, the payment filter, the customer
    and the status tab.

    term finds the transaction number, customer number or name, or salesperson
    number or name anywhere, ignoring case. date_from and date_to (dates or None)
    keep sales on or between them. payment is a key of PAYMENT_FILTERS or None, and
    custno one customer's number or None. with_status is True for Admins and Superadmins.

    Returns the usual dict, plus "amount", "paid" and "owed": the total, the payments and
    the balances still owed (positive balances only, so an overpaid sale does not hide
    what another owes) of the matching active sales, all added up in SQL.
    """
    if not with_status or status not in STATUSES:
        status = "active"
    source = ADMIN_SOURCE if with_status else USER_SOURCE
    direction = "DESC" if descending else "ASC"
    order = ", ".join(f"{c} {direction} NULLS LAST" for c in SORT_COLUMNS.get(sort, SORT_COLUMNS[DEFAULT_SORT]))

    conditions, params = [], []
    if term:
        pattern = like_pattern(term)
        conditions.append("""(x.transno ILIKE %s ESCAPE '!' OR x.custno ILIKE %s ESCAPE '!' OR x.custname ILIKE %s ESCAPE '!'
                             OR x.empno ILIKE %s ESCAPE '!' OR x.salesperson_name ILIKE %s ESCAPE '!')""")
        params += [pattern] * 5
    if date_from:
        conditions.append("x.salesdate >= %s")
        params.append(date_from)
    if date_to:
        conditions.append("x.salesdate <= %s")
        params.append(date_to)
    if payment in PAYMENT_FILTERS:
        conditions.append(PAYMENT_FILTERS[payment][1])
    if custno:
        conditions.append("x.custno = %s")
        params.append(custno)
    where = " AND ".join(conditions) or "TRUE"

    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                f"""SELECT count(*) FILTER (WHERE NOT x.is_deleted), count(*) FILTER (WHERE x.is_deleted), count(*),
                           coalesce(sum(x.total_amount) FILTER (WHERE NOT x.is_deleted), 0),
                           coalesce(sum(x.amount_paid) FILTER (WHERE NOT x.is_deleted), 0),
                           coalesce(sum(x.balance) FILTER (WHERE NOT x.is_deleted AND x.balance > 0), 0)
                      FROM {source} WHERE {where}""",
                params,
            )
            active, inactive, everything, amount, paid, owed = cur.fetchone()
            counts = dict(zip(STATUSES, (active, inactive, everything))) if with_status else None
            total = counts[status] if with_status else active
            pages, page = page_bounds(total, page, page_size)

            cur.execute(
                f"""SELECT x.transno, x.salesdate, x.custno, x.custname, x.empno, x.salesperson_name,
                           x.line_count, x.total_amount, x.is_deleted, x.stamp, x.amount_paid, x.balance, x.payment_status
                      FROM {source}
                     WHERE {STATUS_KEEP[status]} AND {where}
                     ORDER BY {order}
                     LIMIT %s OFFSET %s""",
                params + [page_size, (page - 1) * page_size],
            )
            rows = []
            for r in cur.fetchall():
                row = {"transno": r[0], "salesdate": r[1], "custno": r[2], "custname": r[3], "empno": r[4],
                       "salesperson": r[5], "line_count": r[6], "total_amount": r[7], "is_deleted": r[8], "stamp": r[9],
                       "amount_paid": r[10], "balance": r[11], "payment_status": r[12]}
                if with_status:
                    row["stamp_parts"] = split_stamp(r[9])
                rows.append(row)
    finally:
        conn.close()

    first = (page - 1) * page_size + 1 if rows else 0
    return {
        "rows": rows, "total": total, "page": page, "pages": pages, "first": first,
        "last": first + len(rows) - 1 if rows else 0, "status": status, "counts": counts, "amount": amount,
        "paid": paid, "owed": owed,
    }


def customer_name(custno):
    """A customer's name for the list's customer filter, or None (deleted ones too)."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT custname FROM customer WHERE custno = %s", (custno,))
            row = cur.fetchone()
            return row[0] if row else None
    finally:
        conn.close()


def _next_number(cur):
    """The next automatic transaction number, or None when TR999999 is taken."""
    cur.execute("SELECT max(transno) FROM sales WHERE transno ~ %s", (AUTO_NUMBER_SQL,))
    highest = cur.fetchone()[0]
    following = int(highest[len(NUMBER_PREFIX):]) + 1 if highest else 1
    if following >= 10 ** NUMBER_DIGITS:
        return None
    return f"{NUMBER_PREFIX}{following:0{NUMBER_DIGITS}d}"


def next_number():
    """The number the next new sale will get, to show in the New Sale dialog. Someone
    else may take it first; the number is only fixed when the sale is saved."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            return _next_number(cur)
    finally:
        conn.close()


def form_choices():
    """What the New Sale lists offer: active customers, and active employees with
    their hire and separation dates, so the dialog offers only those employed on the
    sale's date (the server checks it again)."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT custno, custname, payterm FROM customer_active ORDER BY lower(custname), custno")
            customers = [{"code": c, "name": n or c, "payterm": t} for c, n, t in cur.fetchall()]
            cur.execute("""SELECT empno, lastname, firstname, hiredate, sepdate, jobdesc FROM employee_current_job
                            ORDER BY lower(lastname), lower(firstname), empno""")
            people = [{"code": c, "name": f"{last or ''}, {first or ''}".strip(", ") or c,
                       "hired": hired.isoformat() if hired else "", "left": left.isoformat() if left else "",
                       "job": job or ""}
                      for c, last, first, hired, left, job in cur.fetchall()]
    finally:
        conn.close()
    return customers, people


def clean_sale(data, today):
    """Check what the New Sale form sent. Returns (values, errors) like clean_customer.
    The checks that need the database (customer, salesperson and their dates) are in
    create_sale."""
    values, errors = {}, {}
    raw = data.get("salesdate")
    if not isinstance(raw, str) or not raw.strip():
        errors["salesdate"] = "Sale date is required."
    else:
        day = parse_date(raw)
        if day is None:
            errors["salesdate"] = f"Enter a real date between {MIN_DATE} and {MAX_DATE}."
        elif day > today:
            errors["salesdate"] = "A sale cannot be dated in the future."
        else:
            values["salesdate"] = day
    for field, missing in (("custno", "Choose the customer."), ("empno", "Choose the salesperson.")):
        raw = data.get(field)
        code = raw.strip().upper() if isinstance(raw, str) else ""
        if not code:
            errors[field] = missing
        elif not re.fullmatch(r"[A-Z0-9]{1,5}", code):
            errors[field] = "Choose one from the list."
        else:
            values[field] = code
    return values, errors


def create_sale(values, actor_name):
    """Add a sale header with the next transaction number. Returns {"result": OK,
    "transno": ...} or a problem: CUSTOMER_UNAVAILABLE, SALESPERSON_UNAVAILABLE,
    NOT_HIRED_YET or ALREADY_LEFT (with "detail", the date), NUMBERS_USED_UP.

    The customer and the salesperson are locked while the sale is saved, so neither
    can be deleted at the same moment, and the salesperson's separation date cannot
    move before the sale (S3-DEV-05 checks the same rule from the employee's side).
    """
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            # One new sale at a time gets a number, so two saves never take the same one
            cur.execute("SELECT pg_advisory_xact_lock(%s)", (NUMBERING_LOCK,))
            cur.execute("SELECT is_deleted FROM customer WHERE custno = %s FOR SHARE", (values["custno"],))
            customer = cur.fetchone()
            if customer is None or customer[0]:
                return {"result": CUSTOMER_UNAVAILABLE}
            cur.execute("SELECT is_deleted, hiredate, sepdate FROM employee WHERE empno = %s FOR SHARE", (values["empno"],))
            person = cur.fetchone()
            if person is None or person[0]:
                return {"result": SALESPERSON_UNAVAILABLE}
            hired, left = person[1], person[2]
            if hired is not None and values["salesdate"] < hired:
                return {"result": NOT_HIRED_YET, "detail": hired}
            if left is not None and values["salesdate"] > left:
                return {"result": ALREADY_LEFT, "detail": left}
            transno = _next_number(cur)
            if transno is None:
                return {"result": NUMBERS_USED_UP}
            cur.execute(
                "INSERT INTO sales (transno, salesdate, custno, empno) VALUES (%s, %s, %s, %s)",
                (transno, values["salesdate"], values["custno"], values["empno"]),
            )
            return {"result": OK, "transno": transno}
    finally:
        conn.close()



def set_sale_deleted(transno, deleted, actor_name):
    """Soft-delete (deleted=True) or restore (deleted=False) a sale header (S4-DEV-07).

    Deleting follows the DB Admin's rule (S4-DBA-05): no silent cascade. The database
    refuses while the sale has active lines or payments, with error 23503, constraint
    has_active_children and a DETAIL such as "2 active sale line(s) and 1 active
    payment(s) still exist for this sale."; that comes back as HAS_CHILDREN.

    Restoring brings back the header only: its lines and payments stay deleted until
    they are restored on the sale's page. The database never refuses a restore, so
    the app checks what a new sale would need: an active customer, and a salesperson
    who is not deleted and worked here on the sale's date (their separation date may
    have moved while the sale was deleted).

    Returns {"result": ...}: OK, NOT_FOUND, ALREADY_DELETED, ALREADY_ACTIVE,
    HAS_CHILDREN, CUSTOMER_DELETED, SALESPERSON_UNAVAILABLE, NOT_HIRED_YET or
    ALREADY_LEFT (with "detail"). The triggers write the DELETE or RESTORE stamp and
    the audit_log entry.
    """
    conn = get_connection()
    try:
        try:
            with conn, conn.cursor() as cur:
                cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
                # The sale's lock: item and payment changes take it too, so none can slip in meanwhile
                cur.execute("SELECT is_deleted, salesdate, custno, empno FROM sales WHERE transno = %s FOR UPDATE", (transno,))
                row = cur.fetchone()
                if row is None:
                    return {"result": NOT_FOUND}
                is_deleted, salesdate, custno, empno = row
                if is_deleted == deleted:
                    return {"result": ALREADY_DELETED if deleted else ALREADY_ACTIVE}
                if not deleted:
                    cur.execute("SELECT is_deleted FROM customer WHERE custno = %s FOR SHARE", (custno,))
                    customer = cur.fetchone()
                    if customer is None or customer[0]:
                        return {"result": CUSTOMER_DELETED, "detail": custno}
                    cur.execute("SELECT is_deleted, hiredate, sepdate FROM employee WHERE empno = %s FOR SHARE", (empno,))
                    person = cur.fetchone()
                    if person is None or person[0]:
                        return {"result": SALESPERSON_UNAVAILABLE, "detail": empno}
                    if person[1] is not None and salesdate is not None and salesdate < person[1]:
                        return {"result": NOT_HIRED_YET, "detail": person[1]}
                    if person[2] is not None and salesdate is not None and salesdate > person[2]:
                        return {"result": ALREADY_LEFT, "detail": person[2]}
                cur.execute("UPDATE sales SET is_deleted = %s WHERE transno = %s", (deleted, transno))
                return {"result": OK, "deleted": deleted}
        except errors.ForeignKeyViolation as error:
            # The block above has already rolled back. 23503 is also an ordinary foreign key
            # error, so only the DB Admin's has_active_children refusal is read as one.
            if not deleted or error.diag.constraint_name != "has_active_children":
                raise
            return {"result": HAS_CHILDREN, "detail": error.diag.message_detail or ""}
    finally:
        conn.close()
