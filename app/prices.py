"""Price history (S2-DEV-07): the pricehist rows of every product.

A price applies from its effective date until the next active price of the same
product (price_as_of(), S2-DBA-02). The sales screens and views never store a
price: they look it up for the sale date every time. So changing a price that
sales already used would silently change what those sales cost, which guide 2.5
forbids ("old sales keep the price they were sold at"). This module therefore
refuses any add, edit, delete or restore that would change the price of an
existing active sale line, and says which sales are in the way.
"""
import datetime
import re
from decimal import Decimal, InvalidOperation

from app.db import get_connection
from app.listing import STATUSES, TODAY_SQL, like_pattern, page_bounds, split_stamp
from app.products import PRODCODE_RE

PAGE_SIZE = 25
MAX_SEARCH = 100
DEFAULT_SORT = "prodcode"
MAX_PRICE = Decimal("99999999.99")  # unitprice is DECIMAL(10,2)
MIN_DATE = datetime.date(1900, 1, 1)
MAX_DATE = datetime.date(2100, 12, 31)
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")

# The right behind each action (S1-DBA-05 catalogue). The buttons and the server
# checks both read this table, so they cannot disagree.
RIGHTS = {"add": "products.priceAdd", "edit": "products.priceEdit", "delete": "products.priceDelete"}
DELETE_RIGHT_NAME = "Delete Price"

# What the write functions report
OK = "ok"
NOT_FOUND = "not_found"
PRODUCT_NOT_FOUND = "product_not_found"
PRODUCT_DELETED = "product_deleted"
DUPLICATE = "duplicate"  # an active price already has this date
DELETED_DUPLICATE = "deleted_duplicate"  # a deleted price still holds this date
ALREADY_DELETED = "already_deleted"
ALREADY_ACTIVE = "already_active"
USED_BY_SALES = "used_by_sales"  # existing sale lines use this price
WOULD_REPRICE_SALES = "would_reprice_sales"  # the new date would change the price of existing sale lines

# What each sort key orders by. Only these fixed pieces go into the SQL text.
SORT_COLUMNS = {
    "prodcode": "h.prodcode",
    "effdate": "h.effdate",
    "unitprice": "h.unitprice",
}

# Which price rows each tab keeps. The product table also has is_deleted, so the
# column is named with its table here.
STATUS_CONDITIONS = {
    "active": "NOT h.is_deleted",
    "inactive": "h.is_deleted",
    "all": "TRUE",
}

# How many active sale lines fall in a price's window [effdate, next active price).
# These sales get their price from this row.
SALE_LINES_IN_WINDOW = """
    SELECT count(*), min(s.salesdate), max(s.salesdate)
      FROM salesdetail d
      JOIN sales s ON s.transno = d.transno
     WHERE d.prodcode = %(prodcode)s
       AND NOT d.is_deleted AND NOT s.is_deleted
       AND s.salesdate >= %(start)s
       AND (%(end)s::date IS NULL OR s.salesdate < %(end)s::date)"""


def today():
    """Today's date in the Philippines, as the database sees it."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(f"SELECT {TODAY_SQL}")
            return cur.fetchone()[0]
    finally:
        conn.close()


def parse_date(raw):
    """A date from YYYY-MM-DD text, or None if it is not a real date in range."""
    if not isinstance(raw, str) or not DATE_RE.fullmatch(raw.strip()):
        return None
    try:
        value = datetime.date.fromisoformat(raw.strip())
    except ValueError:
        return None
    return value if MIN_DATE <= value <= MAX_DATE else None


def clean_price(data, creating):
    """Check what the form sent. Returns (values, errors) like clean_customer.

    The product code is only read when adding. Edit can change the date and the
    price. The price may be typed with a thousands separator (1,250.00).
    """
    values, errors = {}, {}

    if creating:
        raw = data.get("prodcode")
        code = raw.strip().upper() if isinstance(raw, str) else ""
        if not code:
            errors["prodcode"] = "Choose the product."
        elif not PRODCODE_RE.fullmatch(code):
            errors["prodcode"] = "Choose a product from the list."
        else:
            values["prodcode"] = code

    raw = data.get("effdate")
    if not isinstance(raw, str) or not raw.strip():
        errors["effdate"] = "Effective date is required."
    else:
        effdate = parse_date(raw)
        if effdate is None:
            errors["effdate"] = f"Enter a real date between {MIN_DATE} and {MAX_DATE}."
        else:
            values["effdate"] = effdate

    raw = data.get("unitprice")
    text = str(raw).strip().replace(",", "") if isinstance(raw, (str, int, float)) and not isinstance(raw, bool) else ""
    if not text:
        errors["unitprice"] = "Unit price is required."
    else:
        try:
            price = Decimal(text)
        except InvalidOperation:
            price = None
        if price is None or not price.is_finite():
            errors["unitprice"] = "Enter the price as a number, for example 1250.00."
        elif price <= 0:
            errors["unitprice"] = "Unit price must be more than 0."
        elif price.as_tuple().exponent < -2:
            errors["unitprice"] = "Use at most 2 decimal places."
        elif price > MAX_PRICE:
            errors["unitprice"] = "Unit price must be 99,999,999.99 or less."
        else:
            values["unitprice"] = price.quantize(Decimal("0.01"))
    return values, errors


def price_page(term, product, sort, descending, page, status="active", with_status=False, page_size=PAGE_SIZE):
    """One page of price rows that match the search, the product and the status tab.

    term matches the product code or description anywhere. product, when given,
    is an exact product code: the page then shows that product's history only.
    with_status works as for products: Admins and Superadmins read pricehist and
    product, so deleted rows appear under the tabs. Everyone else reads
    pricehist_active and product_active.

    Each row has prodcode, description, effdate, unitprice, phase ("current" for
    the price that applies today, "scheduled" for a later date, "past" for an
    earlier one, or None for a deleted row) and sale_lines (how many active sale
    lines take their price from this row; a row with sale lines is locked).
    """
    if not with_status or status not in STATUSES:
        status = "active"
    price_source = "pricehist" if with_status else "pricehist_active"
    product_source = "product" if with_status else "product_active"
    keep = STATUS_CONDITIONS[status] if with_status else "TRUE"
    order = SORT_COLUMNS.get(sort, SORT_COLUMNS[DEFAULT_SORT])
    direction = "DESC" if descending else "ASC"

    conditions, params = [], []
    if product:
        conditions.append("h.prodcode = %s")
        params.append(product)
    if term:
        pattern = like_pattern(term)
        conditions.append("(h.prodcode ILIKE %s ESCAPE '!' OR p.description ILIKE %s ESCAPE '!')")
        params += [pattern, pattern]
    where = " AND ".join(conditions) or "TRUE"
    base = f"FROM {price_source} h JOIN {product_source} p ON p.prodcode = h.prodcode WHERE {where}"

    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            counts = None
            if with_status:
                cur.execute(
                    f"SELECT count(*) FILTER (WHERE NOT h.is_deleted), count(*) FILTER (WHERE h.is_deleted), count(*) {base}",
                    params,
                )
                counts = dict(zip(STATUSES, cur.fetchone()))
                total = counts[status]
            else:
                cur.execute(f"SELECT count(*) {base}", params)
                total = cur.fetchone()[0]
            pages, page = page_bounds(total, page, page_size)

            status_columns = ", h.is_deleted, h.stamp" if with_status else ", FALSE, NULL"
            cur.execute(
                f"""WITH active AS (
                        SELECT prodcode, effdate,
                               lead(effdate) OVER (PARTITION BY prodcode ORDER BY effdate) AS next_effdate,
                               max(effdate) FILTER (WHERE effdate <= {TODAY_SQL}) OVER (PARTITION BY prodcode) AS current_effdate
                          FROM pricehist
                         WHERE NOT is_deleted
                    )
                    SELECT h.prodcode, p.description, h.effdate, h.unitprice,
                           CASE WHEN a.effdate IS NULL THEN NULL
                                WHEN h.effdate > {TODAY_SQL} THEN 'scheduled'
                                WHEN h.effdate = a.current_effdate THEN 'current'
                                ELSE 'past' END,
                           CASE WHEN a.effdate IS NULL THEN 0 ELSE (
                               SELECT count(*)
                                 FROM salesdetail d JOIN sales s ON s.transno = d.transno
                                WHERE d.prodcode = h.prodcode AND NOT d.is_deleted AND NOT s.is_deleted
                                  AND s.salesdate >= h.effdate
                                  AND (a.next_effdate IS NULL OR s.salesdate < a.next_effdate)) END
                           {status_columns}
                      FROM {price_source} h
                      JOIN {product_source} p ON p.prodcode = h.prodcode
                      LEFT JOIN active a ON a.prodcode = h.prodcode AND a.effdate = h.effdate
                     WHERE {keep} AND {where}
                     ORDER BY {order} {direction}, h.prodcode ASC, h.effdate DESC
                     LIMIT %s OFFSET %s""",
                params + [page_size, (page - 1) * page_size],
            )
            rows = []
            for r in cur.fetchall():
                row = {
                    "prodcode": r[0], "description": r[1], "effdate": r[2], "unitprice": r[3],
                    "phase": r[4], "sale_lines": r[5], "is_deleted": r[6], "stamp": r[7],
                }
                if with_status:
                    row["stamp_parts"] = split_stamp(r[7])
                rows.append(row)
    finally:
        conn.close()

    first = (page - 1) * page_size + 1 if rows else 0
    return {
        "rows": rows, "total": total, "page": page, "pages": pages, "first": first,
        "last": first + len(rows) - 1 if rows else 0, "status": status, "counts": counts,
    }


def product_summary(prodcode, with_deleted):
    """The product a price page is about: code, description, unit, is_deleted and
    today's price, or None if there is no such product (or it is deleted and
    with_deleted is False)."""
    source = "product" if with_deleted else "product_active"
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT prodcode, description, unit, is_deleted, price_as_of(prodcode) FROM {source} WHERE prodcode = %s",
                (prodcode,),
            )
            row = cur.fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    return {"prodcode": row[0], "description": row[1], "unit": row[2], "is_deleted": row[3], "unitprice": row[4]}


def product_choices():
    """Active products for the Add Price list: (code, description)."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT prodcode, description FROM product_active ORDER BY prodcode")
            return cur.fetchall()
    finally:
        conn.close()


def get_price(prodcode, effdate):
    """One active price, or None."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """SELECT h.prodcode, p.description, h.effdate, h.unitprice
                     FROM pricehist_active h JOIN product p ON p.prodcode = h.prodcode
                    WHERE h.prodcode = %s AND h.effdate = %s""",
                (prodcode, effdate),
            )
            row = cur.fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    return {"prodcode": row[0], "description": row[1], "effdate": row[2].isoformat(), "unitprice": f"{row[3]:.2f}"}


# ---- the sales lock --------------------------------------------------------------

def _next_active_date(cur, prodcode, after, exclude=None):
    """The date of the next active price after this date, ignoring the row dated exclude."""
    cur.execute(
        """SELECT min(effdate) FROM pricehist
            WHERE prodcode = %s AND NOT is_deleted AND effdate > %s
              AND (%s::date IS NULL OR effdate <> %s::date)""",
        (prodcode, after, exclude, exclude),
    )
    return cur.fetchone()[0]


def _sales_in_window(cur, prodcode, start, exclude=None):
    """(count, first sale date, last sale date) of the active sale lines that a price
    dated start would apply to, that is up to the next active price."""
    end = _next_active_date(cur, prodcode, start, exclude)
    cur.execute(SALE_LINES_IN_WINDOW, {"prodcode": prodcode, "start": start, "end": end})
    count, first, last = cur.fetchone()
    return {"count": count, "first": first, "last": last}


def _lock_product(cur, prodcode):
    """Lock the product, so two people changing its prices take turns. Returns
    None, PRODUCT_NOT_FOUND or PRODUCT_DELETED."""
    cur.execute("SELECT is_deleted FROM product WHERE prodcode = %s FOR UPDATE", (prodcode,))
    row = cur.fetchone()
    if row is None:
        return PRODUCT_NOT_FOUND
    return PRODUCT_DELETED if row[0] else None


def create_price(prodcode, effdate, unitprice, actor_name):
    """Add a price. Returns {"result": ...}: OK, PRODUCT_NOT_FOUND, PRODUCT_DELETED,
    DUPLICATE, DELETED_DUPLICATE, or WOULD_REPRICE_SALES with "sales" (count,
    first and last date) when existing sales would take this new price."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            problem = _lock_product(cur, prodcode)
            if problem:
                return {"result": problem}
            cur.execute("SELECT is_deleted FROM pricehist WHERE prodcode = %s AND effdate = %s", (prodcode, effdate))
            existing = cur.fetchone()
            if existing is not None:
                return {"result": DELETED_DUPLICATE if existing[0] else DUPLICATE}
            sales = _sales_in_window(cur, prodcode, effdate)
            if sales["count"]:
                return {"result": WOULD_REPRICE_SALES, "sales": sales}
            cur.execute(
                "INSERT INTO pricehist (effdate, prodcode, unitprice) VALUES (%s, %s, %s)",
                (effdate, prodcode, unitprice),
            )
            return {"result": OK}
    finally:
        conn.close()


def update_price(prodcode, effdate, new_effdate, unitprice, actor_name):
    """Change an active price's date and amount. Returns {"result": ...}: OK,
    NOT_FOUND, PRODUCT_DELETED, DUPLICATE or DELETED_DUPLICATE (the new date is
    taken), USED_BY_SALES (sales use this price now), or WOULD_REPRICE_SALES (sales
    would take it at its new date), the last two with "sales"."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            problem = _lock_product(cur, prodcode)
            if problem == PRODUCT_DELETED:
                return {"result": PRODUCT_DELETED}
            cur.execute(
                "SELECT unitprice FROM pricehist WHERE prodcode = %s AND effdate = %s AND NOT is_deleted",
                (prodcode, effdate),
            )
            row = cur.fetchone()
            if problem or row is None:
                return {"result": NOT_FOUND}
            if new_effdate == effdate and row[0] == unitprice:
                return {"result": OK}  # nothing changes: no checks, no stamp, no audit entry

            used = _sales_in_window(cur, prodcode, effdate, exclude=effdate)
            if used["count"]:
                return {"result": USED_BY_SALES, "sales": used}
            if new_effdate != effdate:
                cur.execute(
                    "SELECT is_deleted FROM pricehist WHERE prodcode = %s AND effdate = %s",
                    (prodcode, new_effdate),
                )
                taken = cur.fetchone()
                if taken is not None:
                    return {"result": DELETED_DUPLICATE if taken[0] else DUPLICATE}
                moved = _sales_in_window(cur, prodcode, new_effdate, exclude=effdate)
                if moved["count"]:
                    return {"result": WOULD_REPRICE_SALES, "sales": moved}
            cur.execute(
                "UPDATE pricehist SET effdate = %s, unitprice = %s WHERE prodcode = %s AND effdate = %s",
                (new_effdate, unitprice, prodcode, effdate),
            )
            return {"result": OK}
    finally:
        conn.close()


def set_price_deleted(prodcode, effdate, deleted, actor_name):
    """Soft-delete (deleted=True) or restore (deleted=False) one price. Returns
    {"result": ...}: OK, NOT_FOUND, ALREADY_DELETED, ALREADY_ACTIVE, PRODUCT_DELETED
    (restore only: restore the product first), USED_BY_SALES (delete) or
    WOULD_REPRICE_SALES (restore), the last two with "sales". The triggers write
    the stamp and the audit_log entry."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            problem = _lock_product(cur, prodcode)
            if problem == PRODUCT_NOT_FOUND:
                return {"result": NOT_FOUND}
            cur.execute("SELECT is_deleted FROM pricehist WHERE prodcode = %s AND effdate = %s", (prodcode, effdate))
            row = cur.fetchone()
            if row is None:
                return {"result": NOT_FOUND}
            if row[0] == deleted:
                return {"result": ALREADY_DELETED if deleted else ALREADY_ACTIVE}
            if not deleted and problem == PRODUCT_DELETED:
                return {"result": PRODUCT_DELETED}
            sales = _sales_in_window(cur, prodcode, effdate, exclude=effdate)
            if sales["count"]:
                return {"result": USED_BY_SALES if deleted else WOULD_REPRICE_SALES, "sales": sales}
            cur.execute(
                "UPDATE pricehist SET is_deleted = %s WHERE prodcode = %s AND effdate = %s",
                (deleted, prodcode, effdate),
            )
            return {"result": OK, "deleted": deleted}
    finally:
        conn.close()


def describe_sales(sales):
    """"3 sale line(s) dated 2010-07-12 to 2010-08-30" in plain words."""
    count, first, last = sales["count"], sales["first"], sales["last"]
    dates = f"dated {first}" if first == last else f"dated {first} to {last}"
    return f"{count} sale line(s) {dates}"
