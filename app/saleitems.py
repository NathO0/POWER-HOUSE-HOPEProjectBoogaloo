"""Sale details (S4-DEV-02): the line items of a sale, one per product.

A line stores only the product and the quantity. Its unit price is never stored: it
is the product's price on the sale's date, price_as_of(prodcode, salesdate), and the
DB Admin's salesdetail_amounts and sales_totals views (S4-DBA-01) work out every
line amount and total from it. So the screen shows that price when a product is
chosen, and refuses a product that has no price on the sale's date.

Rules, besides the database's own (quantity >= 0, one row per sale and product,
the primary key also counting deleted rows):
  * the sale must be active, and the product too;
  * the quantity is more than 0, at most 2 decimals, a whole number for products
    sold per piece, each or package (pc, ea, pkg), and fractions only for metres
    and litres (mtr, ltr);
  * no line may be worth more than 9,999,999,999.99, and no sale may total more:
    the views hold amounts as numeric(12,2), and one bigger number would make them
    fail for every sales screen and report;
  * a change that lowers the total (a smaller quantity, a deleted item) may not take it
    below what has been paid (S4-DEV-03): payments never add up to more than the sale.
"""
import re
from decimal import Decimal, InvalidOperation

from app.db import get_connection
from app.listing import split_stamp

# The rights behind each action (S1-DBA-05 catalogue). The buttons and the server
# checks both read this table, so they cannot disagree. "view" shows the items at all.
RIGHTS = {"view": "sales.detailView", "add": "sales.detailAdd", "edit": "sales.detailEdit", "delete": "sales.detailDelete"}
DELETE_RIGHT_NAME = "Delete Sale Detail"

MAX_QUANTITY = Decimal("99999999.99")      # quantity NUMERIC(10,2)
MAX_AMOUNT = Decimal("9999999999.99")      # line_amount and total_amount NUMERIC(12,2) in the views
WHOLE_UNITS = {"pc", "ea", "pkg"}          # counted in whole numbers
PRODCODE_RE_TEXT = r"[A-Za-z0-9]{1,6}"

# What the changes report
OK = "ok"
NOT_FOUND = "not_found"
SALE_NOT_FOUND = "sale_not_found"
SALE_DELETED = "sale_deleted"
PRODUCT_UNAVAILABLE = "product_unavailable"   # no such product, or deleted
NO_PRICE = "no_price"                         # no price on the sale's date; detail: the date
NOT_WHOLE = "not_whole"                       # detail: the unit
DUPLICATE = "duplicate"                       # the product is already on the sale
DELETED_TWIN = "deleted_twin"                 # a deleted line of the sale has this product
LINE_TOO_LARGE = "line_too_large"
SALE_TOO_LARGE = "sale_too_large"
ALREADY_DELETED = "already_deleted"
ALREADY_ACTIVE = "already_active"
PAID_MORE = "paid_more"                       # detail: (amount paid, the total it would become)


def amount_text(amount):
    """1196.80 as "1,196.80", or a dash when there is none."""
    return "—" if amount is None else f"{amount:,.2f}"


def quantity_text(quantity, unit):
    """10.00 pc as "10", 2.50 mtr as "2.50"."""
    if quantity is None:
        return "—"
    return f"{quantity:,.0f}" if unit in WHOLE_UNITS and quantity == quantity.to_integral_value() else f"{quantity:,.2f}"


def sale_header(transno, with_deleted):
    """One sale for its page, or None if there is no such sale (or it is deleted and
    with_deleted is False). The total comes from sales_totals; a deleted sale has none."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """SELECT s.transno, s.salesdate, s.custno, c.custname, c.payterm, s.empno,
                          TRIM(COALESCE(e.firstname, '') || ' ' || COALESCE(e.lastname, '')),
                          t.line_count, t.total_quantity, t.total_amount, s.is_deleted, s.stamp
                     FROM sales s
                     LEFT JOIN customer c ON c.custno = s.custno
                     LEFT JOIN employee e ON e.empno = s.empno
                     LEFT JOIN sales_totals t ON t.transno = s.transno
                    WHERE s.transno = %s""" + ("" if with_deleted else " AND NOT s.is_deleted"),
                (transno,),
            )
            row = cur.fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    return {"transno": row[0], "salesdate": row[1], "custno": row[2], "custname": row[3], "payterm": row[4],
            "empno": row[5], "salesperson": row[6], "line_count": row[7], "total_quantity": row[8],
            "total_amount": row[9], "is_deleted": row[10], "stamp": row[11],
            "stamp_parts": split_stamp(row[11]) if with_deleted else None}


def sale_items(transno, with_deleted):
    """The sale's line items, by product code, with the unit price on the sale's date and
    the amount. Active lines take both from salesdetail_amounts. Deleted lines (Admins
    only) no longer count, so the same rule is applied to them here in SQL, to show
    what they were."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """SELECT d.prodcode, p.description, p.unit, d.quantity,
                          coalesce(a.unitprice, price_as_of(d.prodcode, s.salesdate)),
                          coalesce(a.line_amount,
                                   ROUND(coalesce(d.quantity, 0) * coalesce(price_as_of(d.prodcode, s.salesdate), 0), 2)::numeric(12,2)),
                          d.is_deleted, d.stamp
                     FROM salesdetail d
                     JOIN sales s ON s.transno = d.transno
                     LEFT JOIN product p ON p.prodcode = d.prodcode
                     LEFT JOIN salesdetail_amounts a ON a.transno = d.transno AND a.prodcode = d.prodcode
                    WHERE d.transno = %s""" + ("" if with_deleted else " AND NOT d.is_deleted") + """
                    ORDER BY d.is_deleted, d.prodcode""",
                (transno,),
            )
            items = []
            for r in cur.fetchall():
                item = {"prodcode": r[0], "description": r[1], "unit": r[2], "quantity": r[3], "unitprice": r[4],
                        "amount": r[5], "is_deleted": r[6], "stamp": r[7]}
                if with_deleted:
                    item["stamp_parts"] = split_stamp(r[7])
                items.append(item)
    finally:
        conn.close()
    return items


def product_choices(salesdate):
    """Active products with their price on the sale's date (None when they have none),
    for the Add Item list."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT prodcode, description, unit, price_as_of(prodcode, %s) FROM product_active ORDER BY prodcode",
                        (salesdate,))
            return [{"code": c, "description": d or c, "unit": u, "price": p} for c, d, u, p in cur.fetchall()]
    finally:
        conn.close()


def products_on_sale(transno):
    """{prodcode: is_deleted} of every line of the sale, deleted ones too: the Add Item list
    marks these, since the same product cannot be added again (salesdetail's primary key)."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT prodcode, is_deleted FROM salesdetail WHERE transno = %s", (transno,))
            return dict(cur.fetchall())
    finally:
        conn.close()


def get_item(transno, prodcode):
    """One active line of an active sale, with its price, or None."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """SELECT a.transno, a.prodcode, a.product_description, a.unit, a.quantity, a.unitprice, a.line_amount
                     FROM salesdetail_amounts a WHERE a.transno = %s AND a.prodcode = %s""",
                (transno, prodcode),
            )
            row = cur.fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    return {"transno": row[0], "prodcode": row[1], "description": row[2], "unit": row[3],
            "quantity": f"{row[4]:.2f}", "unitprice": None if row[5] is None else f"{row[5]:.2f}",
            "amount": f"{row[6]:.2f}"}


def clean_item(data, creating):
    """Check what the form sent. Returns (values, errors) like clean_customer. The product
    is only read when adding: to sell another product, delete the line and add one. The
    checks that need the database (the product's unit and price) are in the write functions."""
    values, errors = {}, {}
    if creating:
        raw = data.get("prodcode")
        code = raw.strip().upper() if isinstance(raw, str) else ""
        if not code:
            errors["prodcode"] = "Choose the product."
        elif not re.fullmatch(PRODCODE_RE_TEXT, code):
            errors["prodcode"] = "Choose one from the list."
        else:
            values["prodcode"] = code
    raw = data.get("quantity")
    text = str(raw).strip().replace(",", "") if isinstance(raw, (str, int, float)) and not isinstance(raw, bool) else ""
    if not text:
        errors["quantity"] = "Quantity is required."
    else:
        try:
            quantity = Decimal(text)
        except InvalidOperation:
            quantity = None
        if quantity is None or not quantity.is_finite():
            errors["quantity"] = "Enter the quantity as a number, for example 10."
        elif quantity <= 0:
            errors["quantity"] = "Quantity must be more than 0."
        elif quantity.as_tuple().exponent < -2:
            errors["quantity"] = "Use at most 2 decimal places."
        elif quantity > MAX_QUANTITY:
            errors["quantity"] = "Quantity must be 99,999,999.99 or less."
        else:
            values["quantity"] = quantity.quantize(Decimal("0.01"))
    return values, errors


def _lock_sale(cur, transno):
    """Lock the sale, so changes to its lines take turns. Returns (problem, salesdate)."""
    cur.execute("SELECT is_deleted, salesdate FROM sales WHERE transno = %s FOR UPDATE", (transno,))
    row = cur.fetchone()
    if row is None:
        return SALE_NOT_FOUND, None
    return (SALE_DELETED if row[0] else None), row[1]


def _paid_problem(cur, transno, new_total):
    """PAID_MORE when the sale's active payments (sales_balances) would add up to more
    than new_total, for a change that lowers the total. Otherwise None."""
    cur.execute("SELECT total_amount, amount_paid FROM sales_balances WHERE transno = %s", (transno,))
    total, paid = cur.fetchone()
    if new_total < total and paid > new_total:
        return {"result": PAID_MORE, "detail": (paid, new_total)}
    return None


def _check_line(cur, transno, prodcode, quantity, salesdate):
    """The checks shared by add, edit and restore: an active product (locked, so it cannot
    be deleted meanwhile), a price on the sale's date, a whole number where the unit
    needs one, amounts the views can hold, and a total that still covers the payments.
    Returns {"result": ...} or None."""
    cur.execute("SELECT is_deleted, unit FROM product WHERE prodcode = %s FOR SHARE", (prodcode,))
    product = cur.fetchone()
    if product is None or product[0]:
        return {"result": PRODUCT_UNAVAILABLE, "detail": prodcode}
    unit = product[1]
    if unit in WHOLE_UNITS and quantity != quantity.to_integral_value():
        return {"result": NOT_WHOLE, "detail": unit}
    cur.execute("SELECT price_as_of(%s, %s)", (prodcode, salesdate))
    price = cur.fetchone()[0]
    if price is None:
        return {"result": NO_PRICE, "detail": salesdate}
    amount = (quantity * price).quantize(Decimal("0.01"))
    if amount > MAX_AMOUNT:
        return {"result": LINE_TOO_LARGE}
    # The sale's total without this line, plus the line's new amount
    cur.execute("SELECT coalesce(sum(line_amount), 0) FROM salesdetail_amounts WHERE transno = %s AND prodcode <> %s",
                (transno, prodcode))
    new_total = cur.fetchone()[0] + amount
    if new_total > MAX_AMOUNT:
        return {"result": SALE_TOO_LARGE}
    return _paid_problem(cur, transno, new_total)


def create_item(transno, values, actor_name):
    """Add a line. Returns {"result": ...}: OK, SALE_NOT_FOUND, SALE_DELETED, DUPLICATE,
    DELETED_TWIN, or a problem from _check_line."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            problem, salesdate = _lock_sale(cur, transno)
            if problem:
                return {"result": problem}
            cur.execute("SELECT is_deleted FROM salesdetail WHERE transno = %s AND prodcode = %s", (transno, values["prodcode"]))
            existing = cur.fetchone()
            if existing is not None:
                return {"result": DELETED_TWIN if existing[0] else DUPLICATE}
            found = _check_line(cur, transno, values["prodcode"], values["quantity"], salesdate)
            if found:
                return found
            cur.execute("INSERT INTO salesdetail (transno, prodcode, quantity) VALUES (%s, %s, %s)",
                        (transno, values["prodcode"], values["quantity"]))
            return {"result": OK}
    finally:
        conn.close()


def update_item(transno, prodcode, quantity, actor_name):
    """Change an active line's quantity. Returns {"result": ...}: OK, NOT_FOUND,
    SALE_DELETED, or a problem from _check_line (PAID_MORE for a smaller quantity
    than the payments allow)."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            problem, salesdate = _lock_sale(cur, transno)
            if problem == SALE_NOT_FOUND:
                return {"result": NOT_FOUND}
            if problem:
                return {"result": problem}
            cur.execute("SELECT quantity FROM salesdetail WHERE transno = %s AND prodcode = %s AND NOT is_deleted",
                        (transno, prodcode))
            row = cur.fetchone()
            if row is None:
                return {"result": NOT_FOUND}
            if row[0] == quantity:
                return {"result": OK}  # nothing changes: no stamp, no audit entry
            found = _check_line(cur, transno, prodcode, quantity, salesdate)
            if found:
                return found
            cur.execute("UPDATE salesdetail SET quantity = %s WHERE transno = %s AND prodcode = %s",
                        (quantity, transno, prodcode))
            return {"result": OK}
    finally:
        conn.close()


def set_item_deleted(transno, prodcode, deleted, actor_name):
    """Soft-delete (deleted=True) or restore (deleted=False) one line. Returns {"result": ...}:
    OK, NOT_FOUND, ALREADY_DELETED, ALREADY_ACTIVE, SALE_DELETED, PAID_MORE for a delete
    that takes the total below the payments, and for a restore a problem from
    _check_line (the product or its price was deleted since, or the sale would total
    too much)."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            problem, salesdate = _lock_sale(cur, transno)
            if problem == SALE_NOT_FOUND:
                return {"result": NOT_FOUND}
            if problem:
                return {"result": problem}
            cur.execute("SELECT is_deleted, quantity FROM salesdetail WHERE transno = %s AND prodcode = %s", (transno, prodcode))
            row = cur.fetchone()
            if row is None:
                return {"result": NOT_FOUND}
            if row[0] == deleted:
                return {"result": ALREADY_DELETED if deleted else ALREADY_ACTIVE}
            if deleted:
                cur.execute("SELECT coalesce(sum(line_amount), 0) FROM salesdetail_amounts WHERE transno = %s AND prodcode <> %s",
                            (transno, prodcode))
                found = _paid_problem(cur, transno, cur.fetchone()[0])
            else:
                found = _check_line(cur, transno, prodcode, row[1], salesdate)
            if found:
                return found
            cur.execute("UPDATE salesdetail SET is_deleted = %s WHERE transno = %s AND prodcode = %s",
                        (deleted, transno, prodcode))
            return {"result": OK, "deleted": deleted}
    finally:
        conn.close()
