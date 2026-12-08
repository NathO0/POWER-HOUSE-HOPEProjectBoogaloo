"""Payments (S4-DEV-03): official receipts recorded against a sale.

What a sale has been paid and what it still owes come from the DB Admin's
sales_balances view (S4-DBA-02), worked out from sales_totals and the active
payments. Nothing here adds up money in Python; the checks only compare a new
payment with the balance the view gives.

Rules, besides the database's own (orno is the primary key, deleted rows included):
  * the receipt number is given automatically: OR and six digits, one more than the
    highest number used so far, deleted payments included, so it is never given twice;
  * the sale must be active and still owe something: a sale without items, or one
    already paid, takes no payment;
  * the payment date is on or after the sale's date and not in the future;
  * the amount is more than 0, at most 2 decimals, at most 99,999,999.99 (the
    column's limit), and never more than the balance, so a sale is never overpaid;
  * a payment is not edited: a wrong one is deleted and recorded again. Restoring a
    deleted one is checked like recording it.
The sale row is locked while a payment is saved. Changes to the sale's items take the
same lock (app/saleitems.py), so a payment and an item change can never both use an
old balance.
"""
from decimal import Decimal, InvalidOperation

from app.db import get_connection
from app.listing import MAX_DATE, MIN_DATE, parse_date, split_stamp

# The rights behind each action (S1-DBA-05 catalogue). The catalogue (guide 3.8) has no
# payment rights, so recording a payment counts as editing the sale and deleting one
# as deleting from it. The buttons and the server checks both read this table.
RIGHTS = {"add": "sales.edit", "delete": "sales.delete"}
DELETE_RIGHT_NAME = "Delete Sale"

NUMBER_PREFIX = "OR"
NUMBER_DIGITS = 6
AUTO_NUMBER_SQL = f"^{NUMBER_PREFIX}[0-9]{{{NUMBER_DIGITS}}}$"
# The sales numbering uses 4_001_001; any other fixed number serves, as long as nothing else uses it
NUMBERING_LOCK = 4_001_002
ORNO_RE_TEXT = r"[A-Za-z0-9]{1,8}"

MAX_AMOUNT = Decimal("99999999.99")  # payment.amount NUMERIC(10,2)

# What the changes report
OK = "ok"
NOT_FOUND = "not_found"
SALE_NOT_FOUND = "sale_not_found"
SALE_DELETED = "sale_deleted"
NO_ITEMS = "no_items"               # the sale has no items, so nothing is due
FULLY_PAID = "fully_paid"
MORE_THAN_BALANCE = "more_than_balance"   # detail: the balance
BEFORE_SALE = "before_sale"               # detail: the sale's date
NUMBERS_USED_UP = "numbers_used_up"       # OR999999 is taken
ALREADY_DELETED = "already_deleted"
ALREADY_ACTIVE = "already_active"


def amount_text(amount):
    """1196.8 as "1,196.80", or a dash when there is none."""
    return "—" if amount is None else f"{amount:,.2f}"


def balance_of(transno):
    """What the sale owes, from sales_balances: total_amount, amount_paid, balance,
    payment_count, payment_status. None for a deleted or unknown sale."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """SELECT total_amount, amount_paid, balance, payment_count, payment_status
                     FROM sales_balances WHERE transno = %s""",
                (transno,),
            )
            row = cur.fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    return {"total_amount": row[0], "amount_paid": row[1], "balance": row[2], "payment_count": row[3], "status": row[4]}


def sale_payments(transno, with_deleted):
    """The sale's payments, oldest first. Admins also get the deleted ones, last."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                "SELECT orno, paydate, amount, is_deleted, stamp FROM payment WHERE transno = %s"
                + ("" if with_deleted else " AND NOT is_deleted")
                + " ORDER BY is_deleted, paydate, orno",
                (transno,),
            )
            rows = cur.fetchall()
    finally:
        conn.close()
    payments = []
    for orno, paydate, amount, is_deleted, stamp in rows:
        payment = {"orno": orno, "paydate": paydate, "amount": amount, "is_deleted": is_deleted, "stamp": stamp}
        if with_deleted:
            payment["stamp_parts"] = split_stamp(stamp)
        payments.append(payment)
    return payments


def _next_number(cur):
    """The next automatic receipt number, or None when OR999999 is taken."""
    cur.execute("SELECT max(orno) FROM payment WHERE orno ~ %s", (AUTO_NUMBER_SQL,))
    highest = cur.fetchone()[0]
    following = int(highest[len(NUMBER_PREFIX):]) + 1 if highest else 1
    if following >= 10 ** NUMBER_DIGITS:
        return None
    return f"{NUMBER_PREFIX}{following:0{NUMBER_DIGITS}d}"


def next_number():
    """The number the next payment will get, to show in the dialog. Someone else may
    take it first; the number is only fixed when the payment is saved."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            return _next_number(cur)
    finally:
        conn.close()


def clean_payment(data, today):
    """Check what the Record Payment form sent. Returns (values, errors) like
    clean_customer. The checks that need the sale (its date and balance) are in
    create_payment."""
    values, errors = {}, {}
    raw = data.get("paydate")
    if not isinstance(raw, str) or not raw.strip():
        errors["paydate"] = "Payment date is required."
    else:
        day = parse_date(raw)
        if day is None:
            errors["paydate"] = f"Enter a real date between {MIN_DATE} and {MAX_DATE}."
        elif day > today:
            errors["paydate"] = "A payment cannot be dated in the future."
        else:
            values["paydate"] = day

    raw = data.get("amount")
    text = str(raw).strip().replace(",", "") if isinstance(raw, (str, int, float)) and not isinstance(raw, bool) else ""
    if not text:
        errors["amount"] = "Amount is required."
    else:
        try:
            amount = Decimal(text)
        except InvalidOperation:
            amount = None
        if amount is None or not amount.is_finite():
            errors["amount"] = "Enter the amount as a number, for example 1,250.00."
        elif amount <= 0:
            errors["amount"] = "Amount must be more than 0."
        elif amount.as_tuple().exponent < -2:
            errors["amount"] = "Use at most 2 decimal places."
        elif amount > MAX_AMOUNT:
            errors["amount"] = "One payment can be at most 99,999,999.99. Record a larger amount as several payments."
        else:
            values["amount"] = amount.quantize(Decimal("0.01"))
    return values, errors


def _lock_sale(cur, transno):
    """Lock the sale, so payments and item changes take turns. Returns (problem, salesdate)."""
    cur.execute("SELECT is_deleted, salesdate FROM sales WHERE transno = %s FOR UPDATE", (transno,))
    row = cur.fetchone()
    if row is None:
        return SALE_NOT_FOUND, None
    return (SALE_DELETED if row[0] else None), row[1]


def _check_payment(cur, transno, paydate, amount, salesdate):
    """The checks shared by recording and restoring: a date on or after the sale's, and
    an amount the sale still owes (sales_balances). Returns {"result": ...} or None."""
    if salesdate is not None and paydate < salesdate:
        return {"result": BEFORE_SALE, "detail": salesdate}
    cur.execute("SELECT total_amount, balance FROM sales_balances WHERE transno = %s", (transno,))
    total, balance = cur.fetchone()
    if total <= 0:
        return {"result": NO_ITEMS}
    if balance <= 0:
        return {"result": FULLY_PAID}
    if amount > balance:
        return {"result": MORE_THAN_BALANCE, "detail": balance}
    return None


def create_payment(transno, values, actor_name):
    """Record a payment with the next receipt number. Returns {"result": OK, "orno": ...,
    "balance": what is left} or a problem: SALE_NOT_FOUND, SALE_DELETED, BEFORE_SALE,
    NO_ITEMS, FULLY_PAID, MORE_THAN_BALANCE, NUMBERS_USED_UP."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            # The numbering lock first, then the sale: every payment takes them in this order
            cur.execute("SELECT pg_advisory_xact_lock(%s)", (NUMBERING_LOCK,))
            problem, salesdate = _lock_sale(cur, transno)
            if problem:
                return {"result": problem}
            found = _check_payment(cur, transno, values["paydate"], values["amount"], salesdate)
            if found:
                return found
            orno = _next_number(cur)
            if orno is None:
                return {"result": NUMBERS_USED_UP}
            cur.execute("INSERT INTO payment (orno, paydate, amount, transno) VALUES (%s, %s, %s, %s)",
                        (orno, values["paydate"], values["amount"], transno))
            cur.execute("SELECT balance FROM sales_balances WHERE transno = %s", (transno,))
            return {"result": OK, "orno": orno, "balance": cur.fetchone()[0]}
    finally:
        conn.close()


def set_payment_deleted(transno, orno, deleted, actor_name):
    """Soft-delete (deleted=True) or restore (deleted=False) one payment of the sale.
    Returns {"result": ...}: OK, NOT_FOUND, ALREADY_DELETED, ALREADY_ACTIVE, SALE_DELETED,
    and for a restore a problem from _check_payment (the sale's items changed since,
    so the payment would now be more than the balance)."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            problem, salesdate = _lock_sale(cur, transno)
            if problem == SALE_NOT_FOUND:
                return {"result": NOT_FOUND}
            if problem:
                return {"result": problem}
            cur.execute("SELECT is_deleted, paydate, amount FROM payment WHERE orno = %s AND transno = %s", (orno, transno))
            row = cur.fetchone()
            if row is None:
                return {"result": NOT_FOUND}
            if row[0] == deleted:
                return {"result": ALREADY_DELETED if deleted else ALREADY_ACTIVE}
            if not deleted:
                found = _check_payment(cur, transno, row[1], row[2], salesdate)
                if found:
                    return found
            cur.execute("UPDATE payment SET is_deleted = %s WHERE orno = %s", (deleted, orno))
            return {"result": OK, "deleted": deleted}
    finally:
        conn.close()
