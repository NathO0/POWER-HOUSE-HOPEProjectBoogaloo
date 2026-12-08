import re

from app.db import get_connection
from app.listing import STATUS_CONDITIONS, STATUSES, TODAY_SQL, clean_text, like_pattern, page_bounds, split_stamp
from app.records import set_record_deleted

PAGE_SIZE = 25
MAX_SEARCH = 100
DEFAULT_SORT = "prodcode"

# The sizes of the product columns, and the units the table accepts (its unit_ck
# rule, required since S2-DBA-03). Keep these in step with the database.
MAX_PRODCODE = 6
MAX_DESCRIPTION = 30
UNITS = ("pc", "ea", "mtr", "pkg", "ltr")
UNIT_NAMES = {"pc": "piece", "ea": "each", "mtr": "meter", "pkg": "package", "ltr": "liter"}
PRODCODE_RE = re.compile(r"[A-Za-z0-9]{1,6}")

# The right behind each action (S1-DBA-05 catalogue). The buttons and the server
# checks both read this table, so they cannot disagree.
RIGHTS = {"add": "products.add", "edit": "products.edit", "delete": "products.delete"}
DELETE_RIGHT_NAME = "Delete Product"

# What create_product and update_product report
OK = "ok"
NOT_FOUND = "not_found"
DUPLICATE = "duplicate"
DELETED_DUPLICATE = "deleted_duplicate"  # the code belongs to a deleted product

# What each sort key orders by. Only these fixed pieces are ever put into the
# SQL text, never anything taken from the request. Products without a price go
# last in both directions.
SORT_COLUMNS = {
    "prodcode": "prodcode",
    "description": "lower(description)",
    "unit": "unit",
    "price": "unitprice",
}

# Where the rows come from (S2-DBA-02). Everyone except Admins and Superadmins
# reads product_current_price: active products only, with today's price. Admins
# read the product table, so deleted products appear too, and the price comes
# from price_as_of(), so every screen and report agrees on it.
USER_SOURCE = "product_current_price"
ADMIN_SOURCE = """(SELECT p.prodcode, p.description, p.unit, price_as_of(p.prodcode) AS unitprice,
                          p.is_deleted, p.stamp
                     FROM product p) AS product_list"""


def product_page(term, unit, sort, descending, page, status="active", with_status=False, page_size=PAGE_SIZE):
    """One page of the products that match the search, the unit filter and the status tab.

    The search finds the term anywhere in the product code or description,
    ignoring case (those two columns have search indexes, S2-DBA-01). status is
    "active", "inactive" or "all". with_status is True only for the roles in
    SEE_DELETED_ROLES: it adds is_deleted and stamp to each row and the number of
    matches on each tab. Without it only "active" is used.

    Each row has prodcode, description, unit and unitprice (today's price in
    Philippine time, or None when the product has no price yet).

    Returns a dict with rows, total (all matches on this tab), page and pages (the
    page number is kept inside the real range), first and last (row numbers
    shown), units (every unit in use, for the filter list), unit (the filter that
    was applied. It is ignored if it is not one of units), status (the tab that
    was used) and counts (matches per tab, or None without with_status).
    """
    if not with_status or status not in STATUSES:
        status = "active"
    source = ADMIN_SOURCE if with_status else USER_SOURCE
    keep = STATUS_CONDITIONS[status] if with_status else "TRUE"
    order = SORT_COLUMNS.get(sort, SORT_COLUMNS[DEFAULT_SORT])
    direction = "DESC" if descending else "ASC"
    columns = "prodcode, description, unit, unitprice" + (", is_deleted, stamp" if with_status else "")

    conn = get_connection()
    try:
        # One connection and one transaction for all the queries
        with conn, conn.cursor() as cur:
            units_source = "product" if with_status else "product_active"
            cur.execute(f"SELECT DISTINCT unit FROM {units_source} WHERE unit IS NOT NULL ORDER BY unit")
            units = [r[0] for r in cur.fetchall()]
            applied = unit if unit in units else None

            # The search and the unit filter are the same on every tab
            conditions, params = [], []
            if term:
                pattern = like_pattern(term)
                conditions.append("(prodcode ILIKE %s ESCAPE '!' OR description ILIKE %s ESCAPE '!')")
                params += [pattern, pattern]
            if applied:
                conditions.append("unit = %s")
                params.append(applied)
            where = " AND ".join(conditions) or "TRUE"

            # Counting does not need the price, so it reads the plain tables
            counts = None
            if with_status:
                cur.execute(
                    f"""SELECT count(*) FILTER (WHERE NOT is_deleted), count(*) FILTER (WHERE is_deleted), count(*)
                          FROM product
                         WHERE {where}""",
                    params,
                )
                counts = dict(zip(STATUSES, cur.fetchone()))
                total = counts[status]
            else:
                cur.execute(f"SELECT count(*) FROM product_active WHERE {where}", params)
                total = cur.fetchone()[0]
            pages, page = page_bounds(total, page, page_size)

            cur.execute(
                f"""SELECT {columns}
                      FROM {source}
                     WHERE {keep} AND {where}
                     ORDER BY {order} {direction} NULLS LAST, prodcode ASC
                     LIMIT %s OFFSET %s""",
                params + [page_size, (page - 1) * page_size],
            )
            rows = []
            for r in cur.fetchall():
                row = {"prodcode": r[0], "description": r[1], "unit": r[2], "unitprice": r[3]}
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
        "units": units,
        "unit": applied,
        "status": status,
        "counts": counts,
    }


def clean_product(data, creating):
    """Check what the form sent.

    Returns (values, errors). values holds the cleaned fields and errors maps a
    field name to a message, so the form can show each message next to its box.
    The product code is only read when creating: it is the primary key and never
    changes. The price is not part of this form: prices live in the price history.
    Anything else in the request is ignored.
    """
    values, errors = {}, {}

    if creating:
        raw = data.get("prodcode")
        code = raw.strip().upper() if isinstance(raw, str) else ""
        if not code:
            errors["prodcode"] = "Product code is required."
        elif not PRODCODE_RE.fullmatch(code):
            errors["prodcode"] = f"Use 1 to {MAX_PRODCODE} letters or digits."
        else:
            values["prodcode"] = code

    value, error = clean_text(data.get("description"), "Description", MAX_DESCRIPTION)
    if error:
        errors["description"] = error
    else:
        values["description"] = value

    raw = data.get("unit")
    unit = raw.strip().lower() if isinstance(raw, str) else ""
    if not unit:
        errors["unit"] = "Choose the unit."
    elif unit not in UNITS:
        errors["unit"] = "Unit must be " + ", ".join(UNITS[:-1]) + " or " + UNITS[-1] + "."
    else:
        values["unit"] = unit
    return values, errors


def get_product(prodcode):
    """One active product, or None."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                "SELECT prodcode, description, unit FROM product_active WHERE prodcode = %s",
                (prodcode,),
            )
            row = cur.fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    return {"prodcode": row[0], "description": row[1], "unit": row[2]}


def create_product(prodcode, description, unit, actor_name):
    """Add a product. Returns OK, DUPLICATE or DELETED_DUPLICATE.

    The code counts as taken whatever its case, and also when it belongs to a
    deleted product (restoring is a separate action). The database triggers on the
    product table fill in the stamp and write the audit_log entry, using the name
    given to app.username. A new product has no price until one is added to its
    price history, so the list shows a dash for it.
    """
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            cur.execute("SELECT is_deleted FROM product WHERE upper(prodcode) = upper(%s)", (prodcode,))
            existing = cur.fetchone()
            if existing is not None:
                return DELETED_DUPLICATE if existing[0] else DUPLICATE
            cur.execute(
                """INSERT INTO product (prodcode, description, unit)
                   VALUES (%s, %s, %s)
                   ON CONFLICT (prodcode) DO NOTHING
                   RETURNING prodcode""",
                (prodcode, description, unit),
            )
            # No row back means someone saved the same code a moment ago
            return OK if cur.fetchone() is not None else DUPLICATE
    finally:
        conn.close()


def update_product(prodcode, description, unit, actor_name):
    """Change an active product's description and unit. Returns OK or NOT_FOUND."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            cur.execute(
                """UPDATE product
                      SET description = %s, unit = %s
                    WHERE prodcode = %s AND NOT is_deleted""",
                (description, unit, prodcode),
            )
            return OK if cur.rowcount == 1 else NOT_FOUND
    finally:
        conn.close()


def set_product_deleted(prodcode, deleted, actor_name):
    """Soft-delete (deleted=True) or restore (deleted=False) one product.

    See set_record_deleted in app/records.py. The database refuses to delete a
    product while it has active sale lines or active prices (S2-DBA-04), and its
    reason, for example "0 active sale line(s) and 1 active price(s) still exist
    for this product.", comes back in "detail". Every sample product has a price,
    so a product's prices have to be deleted first. Deleting a product does not
    delete its prices for you: they have their own Delete Price right. Restoring a
    product does not restore its prices either.
    """
    return set_record_deleted("product", prodcode, deleted, actor_name)


def product_detail(prodcode, with_deleted):
    """Everything the product page shows (S2-DEV-08), or None if there is no such
    product (or it is deleted and with_deleted is False).

    current_price is price_as_of() for today in Philippine time, the same value as
    the list and every report, and current_since the date that price started.
    next_price and next_date are the next scheduled change, if there is one.
    price_count counts the active prices, and sale_lines the active sale lines.
    """
    source = "product" if with_deleted else "product_active"
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                f"""SELECT p.prodcode, p.description, p.unit, p.is_deleted, p.stamp,
                           price_as_of(p.prodcode),
                           (SELECT max(effdate) FROM pricehist
                             WHERE prodcode = p.prodcode AND NOT is_deleted AND effdate <= {TODAY_SQL}),
                           n.effdate, n.unitprice,
                           (SELECT count(*) FROM pricehist WHERE prodcode = p.prodcode AND NOT is_deleted),
                           (SELECT count(*) FROM salesdetail d JOIN sales s ON s.transno = d.transno
                             WHERE d.prodcode = p.prodcode AND NOT d.is_deleted AND NOT s.is_deleted)
                      FROM {source} p
                      LEFT JOIN LATERAL (
                           SELECT effdate, unitprice FROM pricehist
                            WHERE prodcode = p.prodcode AND NOT is_deleted AND effdate > {TODAY_SQL}
                            ORDER BY effdate LIMIT 1) n ON TRUE
                     WHERE p.prodcode = %s""",
                (prodcode,),
            )
            r = cur.fetchone()
    finally:
        conn.close()
    if r is None:
        return None
    return {
        "prodcode": r[0], "description": r[1], "unit": r[2], "is_deleted": r[3], "stamp": r[4],
        "stamp_parts": split_stamp(r[4]), "current_price": r[5], "current_since": r[6],
        "next_date": r[7], "next_price": r[8], "price_count": r[9], "sale_lines": r[10],
    }
