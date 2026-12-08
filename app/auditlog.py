"""The audit log viewer (S4-DEV-08), for the Superadmin only.

Every add, edit, delete and restore on the business tables is written to audit_log by the
DB Admin's triggers (S1-DBA-06), and every rights change by the Rights dialog (app/rights.py).
This reads it through the DB Admin's search_audit_log() (S4-DBA-04): its filters, its order
(newest first), its Philippine time, its changed_fields for edits, and its page size limits
(1 to 500) and total_count all stay in the database.

The search function matches the person and the search text with ILIKE, whose escape
character is the backslash, so a typed _ or % is escaped as the DB Admin's notes ask:
"ana_s" finds "ana_s" and not "anaXs".

What is shown of each entry is decided here: a label for each table and column, the old and
new values side by side for an edit, the values for the other actions, and a link to the
record's own screen. Columns that could hold a secret are never shown, though no audited
table has one today (app_user and password_reset_token are not audited).
"""
import json
from decimal import Decimal

from flask import url_for

from app.db import get_connection

PAGE_SIZE = 50          # the DB Admin's default
MAX_TEXT = 100

ACTIONS = {"ADD": "Add", "EDIT": "Edit", "DELETE": "Delete", "RESTORE": "Restore"}

# What each audited table is called on the screen
TABLE_LABELS = {
    "customer": "Customer",
    "product": "Product",
    "pricehist": "Price",
    "department": "Department",
    "job": "Job",
    "employee": "Employee",
    "jobhistory": "Job history",
    "sales": "Sale",
    "salesdetail": "Sale item",
    "payment": "Payment",
    "user_permission": "User right",
}

# What each column is called on the screen; any other shows its own name
FIELD_LABELS = {
    "custno": "Customer no.", "custname": "Customer name", "address": "Address", "payterm": "Pay term",
    "prodcode": "Product code", "description": "Description", "unit": "Unit", "unitprice": "Unit price",
    "effdate": "Effective date", "deptcode": "Department code", "deptname": "Department name",
    "jobcode": "Job code", "jobdesc": "Job title", "empno": "Employee no.", "lastname": "Last name",
    "firstname": "First name", "gender": "Gender", "birthdate": "Birth date", "hiredate": "Hire date",
    "sepdate": "Separation date", "salary": "Salary", "transno": "Transaction no.", "salesdate": "Sale date",
    "quantity": "Quantity", "orno": "Receipt no.", "paydate": "Payment date", "amount": "Amount",
    "user_id": "User ID", "perm_code": "Right", "is_deleted": "Deleted", "stamp": "Stamp",
}
HIDDEN_FIELDS = {"stamp", "password_hash", "token_hash"}  # the stamp repeats the entry; the others are secrets


def escape_like(value):
    """The DB Admin's escape for search_audit_log's ILIKE (backslash is its escape character)."""
    if not value or not value.strip():
        return None
    return value.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def table_choices():
    """The tables the log has entries for, with their labels, for the Table filter."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT DISTINCT table_name FROM audit_log ORDER BY table_name")
            names = [n for (n,) in cur.fetchall()]
    finally:
        conn.close()
    return sorted(((n, TABLE_LABELS.get(n, n)) for n in names), key=lambda pair: pair[1])


def _values(text):
    """jsonb as text into a dict, keeping numbers exact (36000.00 stays 36000.00)."""
    return json.loads(text, parse_float=Decimal) if text else None


def value_text(value):
    """One value as the screen shows it."""
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, Decimal):
        return f"{value:,.2f}" if value.as_tuple().exponent < 0 else f"{value:,}"
    return str(value)


def _record(table, key, values, right_user):
    """(title, subtitle, link) for one entry's record, from its key and values."""
    v = values or {}
    label = TABLE_LABELS.get(table, table)
    if table == "salesdetail":
        transno, prodcode = v.get("transno"), v.get("prodcode")
        return f"{label} {prodcode} of {transno}", None, url_for("sales.sale_view", transno=transno) if transno else None
    if table == "payment":
        transno = v.get("transno")
        return f"{label} {key}", f"for sale {transno}" if transno else None, url_for("sales.sale_view", transno=transno) if transno else None
    if table == "sales":
        return f"{label} {key}", v.get("custno") and f"customer {v.get('custno')}", url_for("sales.sale_view", transno=key)
    if table == "jobhistory":
        empno = v.get("empno")
        return (f"{label} of {empno}", f"{v.get('jobcode')} from {v.get('effdate')}",
                url_for("hr.job_history_list", employee=empno) if empno else None)
    if table == "pricehist":
        prodcode = v.get("prodcode")
        return f"{label} of {prodcode}", f"from {v.get('effdate')}", url_for("products.product_view", prodcode=prodcode) if prodcode else None
    if table == "employee":
        name = ", ".join(x for x in (v.get("lastname"), v.get("firstname")) if x)
        return f"{label} {key}", name or None, url_for("hr.employee_view", empno=key)
    if table == "customer":
        return f"{label} {key}", v.get("custname"), url_for("customers.customer_list", q=key, status="all")
    if table == "product":
        return f"{label} {key}", v.get("description"), url_for("products.product_view", prodcode=key)
    if table == "department":
        return f"{label} {key}", v.get("deptname"), url_for("hr.department_list", q=key, status="all")
    if table == "job":
        return f"{label} {key}", v.get("jobdesc"), url_for("hr.job_list", q=key, status="all")
    if table == "user_permission":
        return f"{label} {v.get('perm_code') or key}", f"of {right_user}" if right_user else None, url_for("users.users_page")
    return f"{label} {key}", None, None


def _entry(row):
    audit_id, table, action, key, by, at, changed, old_text, new_text, _total, right_user = row
    old, new = _values(old_text), _values(new_text)
    title, subtitle, link = _record(table, key or "", new or old, right_user)
    if action == "EDIT":
        # The DB Admin's changed_fields (stamp left out), with the values before and after
        details = [{"field": FIELD_LABELS.get(f, f), "name": f, "before": value_text((old or {}).get(f)),
                    "after": value_text((new or {}).get(f))} for f in (changed or []) if f not in HIDDEN_FIELDS]
    else:
        # The record's values: as added, or as they were when it was deleted or restored
        shown = new if new is not None else old
        details = [{"field": FIELD_LABELS.get(f, f), "name": f, "value": value_text(x)}
                   for f, x in (shown or {}).items() if f not in HIDDEN_FIELDS]
    return {"audit_id": audit_id, "table": table, "table_label": TABLE_LABELS.get(table, table), "action": action,
            "action_label": ACTIONS.get(action, action), "key": key, "by": by, "at": at, "title": title,
            "subtitle": subtitle, "link": link, "details": details}


def search(table=None, action=None, by=None, text=None, date_from=None, date_to=None, page=1, page_size=PAGE_SIZE):
    """One page of the log, newest first: {"entries", "total", "page", "pages", "first", "last"}.
    A page past the end shows the last page."""
    page = max(page or 1, 1)

    def run(offset, limit):
        conn = get_connection()
        try:
            with conn, conn.cursor() as cur:
                cur.execute(
                    r"""SELECT f.audit_id, f.table_name, f.action, f.record_key, f.action_by, f.action_at_manila,
                               f.changed_fields, f.old_values::text, f.new_values::text, f.total_count, u.email
                          FROM search_audit_log(%s, %s, %s, %s, %s, %s, %s, %s) f
                          LEFT JOIN app_user u
                            ON f.table_name = 'user_permission'
                           AND u.user_id = CASE WHEN f.record_key ~ '^[0-9]{1,18}\|' THEN split_part(f.record_key, '|', 1)::bigint END
                         ORDER BY f.action_at DESC, f.audit_id DESC""",
                    (table or None, action or None, escape_like(by), escape_like(text), date_from, date_to, limit, offset),
                )
                return cur.fetchall()
        finally:
            conn.close()

    rows = run((page - 1) * page_size, page_size)
    if not rows and page > 1:
        # Past the end: find how many there are, and show the last page
        first = run(0, 1)
        total = first[0][9] if first else 0
        page = max((total + page_size - 1) // page_size, 1)
        rows = run((page - 1) * page_size, page_size) if total else []
    total = rows[0][9] if rows else 0
    pages = max((total + page_size - 1) // page_size, 1)
    first = (page - 1) * page_size + 1 if rows else 0
    return {"entries": [_entry(r) for r in rows], "total": total, "page": page, "pages": pages,
            "first": first, "last": first + len(rows) - 1 if rows else 0}
