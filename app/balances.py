"""Customer balances (S4-DEV-06): what each customer has bought, paid and still owes.

Everything comes from the DB Admin's customer_balances view (S4-DBA-02), which adds up
sales_balances per active customer: transaction_count, total_sales, total_paid,
total_balance (total_sales - total_paid, so an overpayment makes it negative) and
unpaid_or_partial_count (their sales that still owe something). The page's totals are
added up in SQL over the same view.

The view holds its sums as numeric(12,2). A customer whose sales add up to more than
9,999,999,999.99 makes it fail; customer_page() lets that error through and the page
says so (TooLarge below).
"""
from psycopg2 import errors

from app.db import get_connection
from app.listing import like_pattern, page_bounds

PAGE_SIZE = 25
MAX_SEARCH = 100
DEFAULT_SORT = "balance"

# The Show filter: what each choice keeps. Only these fixed pieces go into the SQL.
SHOW = {
    "all": ("All customers", "TRUE"),
    "owing": ("Still owing", "b.total_balance > 0"),
    "paid": ("Paid up", "b.total_sales > 0 AND b.total_balance = 0"),
    "overpaid": ("Paid more than they bought", "b.total_balance < 0"),
    "none": ("No sales yet", "b.transaction_count = 0"),
}
DEFAULT_SHOW = "all"

# What each sort key orders by, in order: the DB Admin's order (largest balance, then name)
# is the default, and every other key ends with the name and number so the order is fixed.
SORT_COLUMNS = {
    "balance": ["b.total_balance", "lower(b.custname)", "b.custno"],
    "customer": ["lower(b.custname)", "b.custno"],
    "sales": ["b.total_sales", "lower(b.custname)", "b.custno"],
    "paid": ["b.total_paid", "lower(b.custname)", "b.custno"],
    "count": ["b.transaction_count", "lower(b.custname)", "b.custno"],
}
DESCENDING_FIRST = {"balance", "sales", "paid", "count"}  # amounts and counts read largest first


class TooLarge(Exception):
    """customer_balances could not add up a customer's sales (more than numeric(12,2))."""


def customer_page(term, show, sort, descending, page, page_size=PAGE_SIZE):
    """One page of customers with their balances. term finds the customer number or name
    anywhere, ignoring case. Returns the usual dict (rows, total, page, pages, first, last)
    plus "sums": total_sales, total_paid and owed (positive balances only) of every match."""
    show = show if show in SHOW else DEFAULT_SHOW
    direction = "DESC" if descending else "ASC"
    keys = SORT_COLUMNS.get(sort, SORT_COLUMNS[DEFAULT_SORT])
    # The amount or count goes the chosen way; the name and number after it always read A to Z
    order = ", ".join(f"{c} {direction if i == 0 else 'ASC'}" for i, c in enumerate(keys))

    conditions, params = [SHOW[show][1]], []
    if term:
        pattern = like_pattern(term)
        conditions.append("(b.custno ILIKE %s ESCAPE '!' OR b.custname ILIKE %s ESCAPE '!')")
        params += [pattern, pattern]
    where = " AND ".join(conditions)

    conn = get_connection()
    try:
        try:
            with conn, conn.cursor() as cur:
                cur.execute(
                    f"""SELECT count(*), coalesce(sum(b.total_sales), 0), coalesce(sum(b.total_paid), 0),
                               coalesce(sum(b.total_balance) FILTER (WHERE b.total_balance > 0), 0)
                          FROM customer_balances b WHERE {where}""",
                    params,
                )
                total, sold, paid, owed = cur.fetchone()
                pages, page = page_bounds(total, page, page_size)
                cur.execute(
                    f"""SELECT b.custno, b.custname, b.payterm, b.transaction_count, b.total_sales, b.total_paid,
                               b.total_balance, b.unpaid_or_partial_count
                          FROM customer_balances b
                         WHERE {where}
                         ORDER BY {order}
                         LIMIT %s OFFSET %s""",
                    params + [page_size, (page - 1) * page_size],
                )
                names = ["custno", "custname", "payterm", "transaction_count", "total_sales", "total_paid",
                         "total_balance", "open_count"]
                rows = [dict(zip(names, r)) for r in cur.fetchall()]
        except errors.NumericValueOutOfRange as error:
            raise TooLarge from error
    finally:
        conn.close()

    first = (page - 1) * page_size + 1 if rows else 0
    return {
        "rows": rows, "total": total, "page": page, "pages": pages, "first": first,
        "last": first + len(rows) - 1 if rows else 0, "show": show,
        "sums": {"total_sales": sold, "total_paid": paid, "owed": owed},
    }
