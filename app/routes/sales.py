"""Sales screens (Sprint 4): the sales list and the New Sale header (S4-DEV-01), the
sale page with its line items (S4-DEV-02), and its payments (S4-DEV-03)."""
import psycopg2
from flask import Blueprint, abort, current_app, jsonify, render_template, request, url_for

from app import balances, payments, saleitems, sales
from app.audit import audit_name
from app.listing import SEE_DELETED_ROLES, list_status, parse_date, today
from app.navigation import build_nav, module_access
from app.permissions import action_flags, checks_module_inside, right_required, roles_required
from app.records import can_restore
from app.security import current_user, login_required

sales_bp = Blueprint("sales", __name__)

# The Sales sub-menu (S4-DEV-06): the sales list and the customer balances. Any Sales right opens both.
SALES_SCREENS = [("sales.sale_list", "Sales"), ("sales.customer_balances", "Customer balances")]

FIX_FIELDS = "Please fix the highlighted fields."
SERVER_ERROR = "Server error. Please try again."


@sales_bp.get("/sales")
@login_required
@checks_module_inside("sales")
def sale_list():
    user = current_user()
    modules = module_access(user)
    # Any Sales right opens the Sales screens, as for the other modules
    module = next((m for m in modules if m["module_code"] == "sales"), None)
    if module is None or not module["accessible"]:
        abort(403)
    granted = {r["perm_code"] for r in module["rights"] if r["granted"]}
    status, default_status, see_deleted = list_status(user["role_code"], request.args.get("status"))

    q = request.args.get("q", "").strip()[:sales.MAX_SEARCH]
    date_from = parse_date(request.args.get("from", ""))
    date_to = parse_date(request.args.get("to", ""))
    if date_from and date_to and date_from > date_to:
        date_from, date_to = date_to, date_from  # a reversed range still means the same days
    sort = request.args.get("sort", sales.DEFAULT_SORT)
    if sort not in sales.SORT_COLUMNS:
        sort = sales.DEFAULT_SORT
    default_desc = sort in sales.DESCENDING_FIRST
    descending = {"desc": True, "asc": False}.get(request.args.get("dir"), default_desc)
    page = request.args.get("page", 1, type=int)
    # The balance filters (S4-DEV-06): what the sale still owes, and one customer's sales
    # (Customer balances links here). A value the filters do not offer is ignored.
    payment = request.args.get("pay", "")
    payment = payment if payment in sales.PAYMENT_FILTERS else None
    custno = request.args.get("customer", "").strip().upper()
    custno = custno if sales.CUSTNO_RE.fullmatch(custno) else None

    data = sales.sale_page(q, date_from, date_to, sort, descending, page, status=status, with_status=see_deleted,
                           payment=payment, custno=custno)

    def link(**changes):
        args = {
            "q": q or None,
            "from": date_from.isoformat() if date_from else None,
            "to": date_to.isoformat() if date_to else None,
            "pay": payment,
            "customer": custno,
            "status": data["status"] if data["status"] != default_status else None,
            "sort": sort if sort != sales.DEFAULT_SORT else None,
            "dir": None if descending == default_desc else ("desc" if descending else "asc"),
            "page": None,
        }
        args.update(changes)
        return url_for("sales.sale_list", **args)

    def page_link(number):
        return link(page=number if number > 1 else None)

    def sort_link(key):
        key_desc = key in sales.DESCENDING_FIRST
        want_desc = (not descending) if sort == key else key_desc
        return link(sort=key if key != sales.DEFAULT_SORT else None,
                    dir=None if want_desc == key_desc else ("desc" if want_desc else "asc"), page=None)

    def status_link(key):
        return link(status=key if key != default_status else None, page=None)

    # The New Sale button follows the right (RIGHTS in app/sales.py), and the route
    # below checks it again on every save.
    flags = action_flags(granted, sales.RIGHTS, see_deleted)
    form = None
    if flags["can_add"]:
        customers, people = sales.form_choices()
        form = {"customers": customers, "people": people, "today": today().isoformat(), "next_number": sales.next_number()}
    return render_template(
        "sales.html",
        nav=build_nav(user, modules),
        data=data,
        q=q,
        date_from=date_from,
        date_to=date_to,
        filtered=bool(q or date_from or date_to or payment or custno),
        payment=payment,
        payment_filters=sales.PAYMENT_FILTERS,
        custno=custno,
        customer_name=sales.customer_name(custno) if custno else None,
        customer_clear_link=link(customer=None, page=None),
        sales_screens=SALES_SCREENS,
        sort=sort,
        descending=descending,
        default_status=default_status,
        page_link=page_link,
        sort_link=sort_link,
        status_link=status_link,
        clear_link=link(q=None, **{"from": None, "to": None}, pay=None, customer=None, page=None),
        see_deleted=see_deleted,
        amount_text=sales.amount_text,
        form=form,
        **flags,
    )


@sales_bp.get("/sales/balances")
@login_required
@checks_module_inside("sales")
def customer_balances():
    """Customer balances (S4-DEV-06): what each active customer bought, paid and still owes,
    from the DB Admin's customer_balances view, largest balance first. Any Sales right opens
    it, as the sales list. Each customer links to their sales on the list."""
    user = current_user()
    modules = module_access(user)
    module = next((m for m in modules if m["module_code"] == "sales"), None)
    if module is None or not module["accessible"]:
        abort(403)

    q = request.args.get("q", "").strip()[:balances.MAX_SEARCH]
    show = request.args.get("show", balances.DEFAULT_SHOW)
    show = show if show in balances.SHOW else balances.DEFAULT_SHOW
    sort = request.args.get("sort", balances.DEFAULT_SORT)
    if sort not in balances.SORT_COLUMNS:
        sort = balances.DEFAULT_SORT
    default_desc = sort in balances.DESCENDING_FIRST
    descending = {"desc": True, "asc": False}.get(request.args.get("dir"), default_desc)
    page = request.args.get("page", 1, type=int)

    try:
        data = balances.customer_page(q, show, sort, descending, page)
        too_large = False
    except balances.TooLarge:
        current_app.logger.warning("Customer balances: a customer's sales add up to more than numeric(12,2)")
        data, too_large = None, True

    def link(**changes):
        args = {
            "q": q or None,
            "show": show if show != balances.DEFAULT_SHOW else None,
            "sort": sort if sort != balances.DEFAULT_SORT else None,
            "dir": None if descending == default_desc else ("desc" if descending else "asc"),
            "page": None,
        }
        args.update(changes)
        return url_for("sales.customer_balances", **args)

    def sort_link(key):
        key_desc = key in balances.DESCENDING_FIRST
        want_desc = (not descending) if sort == key else key_desc
        return link(sort=key if key != balances.DEFAULT_SORT else None,
                    dir=None if want_desc == key_desc else ("desc" if want_desc else "asc"), page=None)

    return render_template(
        "customer_balances.html",
        nav=build_nav(user, modules),
        data=data,
        too_large=too_large,
        q=q,
        show=show,
        show_choices=balances.SHOW,
        filtered=bool(q or show != balances.DEFAULT_SHOW),
        sort=sort,
        descending=descending,
        page_link=lambda number: link(page=number if number > 1 else None),
        sort_link=sort_link,
        clear_link=link(q=None, show=None, page=None),
        amount_text=sales.amount_text,
        sales_screens=SALES_SCREENS,
    )


@sales_bp.post("/api/sales")
@right_required(sales.RIGHTS["add"])
def api_add_sale():
    """New Sale: the header only. The transaction number is assigned here."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, error="Invalid request."), 400
    try:
        values, errors = sales.clean_sale(data, today())
        if errors:
            return jsonify(ok=False, error=FIX_FIELDS, errors=errors), 400
        outcome = sales.create_sale(values, audit_name(current_user()))
    except psycopg2.Error:
        current_app.logger.exception("Adding a sale failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500

    result, detail = outcome["result"], outcome.get("detail")
    problems = {
        sales.CUSTOMER_UNAVAILABLE: ("custno", "This customer is not available. Choose an active customer."),
        sales.SALESPERSON_UNAVAILABLE: ("empno", "This employee is not available. Choose an active employee."),
        sales.NOT_HIRED_YET: ("empno", f"This salesperson was hired on {detail}, after the sale's date."),
        sales.ALREADY_LEFT: ("empno", f"This salesperson left on {detail}, before the sale's date."),
    }
    if result in problems:
        field, message = problems[result]
        return jsonify(ok=False, error=message, errors={field: message}), 400
    if result == sales.NUMBERS_USED_UP:
        return jsonify(ok=False, error="Every transaction number up to TR999999 is used. Ask the DB Admin."), 409
    return jsonify(ok=True, sale={"transno": outcome["transno"], "salesdate": values["salesdate"].isoformat(),
                                  "custno": values["custno"], "empno": values["empno"]}), 201



# ---- The sale page and its line items (S4-DEV-02) -------------------------------------------
# The items need View Sale Details; adding, editing and deleting them need their own rights too.

SALE_NOT_FOUND = "Sale not found."
# Working on a sale's items also needs View Sale Details (S4-DEV-07): the items, and the prices in
# them, are only shown with it, so the item rights do nothing without it (the Rights dialog says so).
ITEMS_SEEN = (saleitems.RIGHTS["view"],)
ITEM_NOT_FOUND = "Item not found."


def _sale_code(transno):
    code = transno.upper()
    return code if sales.TRANSNO_RE.fullmatch(code) else None


# ---- Delete and restore a sale (S4-DEV-07) ---------------------------------------------------
# Delete Sale deletes; an Admin or Superadmin with Delete Sale restores (RIGHTS in app/sales.py).

def change_sale_deleted(transno, deleted):
    """Shared by Delete and Restore. A refusal is 409 with the reason in "detail"."""
    code = _sale_code(transno)
    if code is None:
        return jsonify(ok=False, error=SALE_NOT_FOUND), 404
    try:
        outcome = sales.set_sale_deleted(code, deleted, audit_name(current_user()))
    except psycopg2.Error:
        current_app.logger.exception("Deleting a sale failed" if deleted else "Restoring a sale failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500
    result, detail = outcome["result"], outcome.get("detail")
    if result == sales.OK:
        return jsonify(ok=True, key=code, is_deleted=deleted)
    if result == sales.NOT_FOUND:
        return jsonify(ok=False, error=SALE_NOT_FOUND), 404
    if result == sales.ALREADY_DELETED:
        return jsonify(ok=False, error=f"Sale {code} is already deleted."), 409
    if result == sales.ALREADY_ACTIVE:
        return jsonify(ok=False, error=f"Sale {code} is already active."), 409
    if result == sales.HAS_CHILDREN:
        # The DB Admin's DETAIL says what is in the way (S4-DBA-05), and the rest says what to do
        return jsonify(ok=False, error=f"Sale {code} cannot be deleted yet. Delete its items and payments on its page first.",
                       detail=detail), 409
    reasons = {
        sales.CUSTOMER_DELETED: f"Its customer {detail} is deleted. Restore the customer first.",
        sales.SALESPERSON_UNAVAILABLE: f"Its salesperson {detail} is deleted. Restore the employee first.",
        sales.NOT_HIRED_YET: f"Its salesperson was hired on {detail}, after the sale's date.",
        sales.ALREADY_LEFT: f"Its salesperson left on {detail}, before the sale's date.",
    }
    return jsonify(ok=False, error=f"Sale {code} cannot be restored.", detail=reasons[result]), 409


@sales_bp.delete("/api/sales/<transno>")
@right_required(sales.RIGHTS["delete"])
def api_delete_sale(transno):
    return change_sale_deleted(transno, True)


@sales_bp.post("/api/sales/<transno>/restore")
@roles_required(*SEE_DELETED_ROLES)
@right_required(sales.RIGHTS["delete"])
def api_restore_sale(transno):
    return change_sale_deleted(transno, False)


@sales_bp.get("/sales/<transno>")
@login_required
@checks_module_inside("sales")
def sale_view(transno):
    """One sale: its header and payments for anyone with a Sales right, and its items with
    their prices for View Sale Details. Users cannot open a deleted sale; Admins see it
    read-only."""
    user = current_user()
    modules = module_access(user)
    module = next((m for m in modules if m["module_code"] == "sales"), None)
    if module is None or not module["accessible"]:
        abort(403)
    granted = {r["perm_code"] for r in module["rights"] if r["granted"]}
    see_deleted = user["role_code"] in SEE_DELETED_ROLES

    code = _sale_code(transno)
    if code is None:
        abort(404)
    sale = saleitems.sale_header(code, with_deleted=see_deleted)
    if sale is None:
        abort(404)

    can_view_items = saleitems.RIGHTS["view"] in granted
    items = saleitems.sale_items(code, with_deleted=see_deleted) if can_view_items else None
    # The buttons follow the rights (RIGHTS in app/saleitems.py) and the routes below check
    # them again. Items are worked on where they are seen, and a deleted sale is read-only.
    flags = {name: allowed and can_view_items and not sale["is_deleted"]
             for name, allowed in action_flags(granted, saleitems.RIGHTS, see_deleted).items()}
    products = saleitems.product_choices(sale["salesdate"]) if flags["can_add"] else None

    # Payments (S4-DEV-03): what is paid and owed comes from sales_balances (None for a deleted sale)
    balance = payments.balance_of(code)
    pay = action_flags(granted, payments.RIGHTS, see_deleted)
    pay_flags = {"can_pay": pay["can_add"] and not sale["is_deleted"],
                 "can_delete_payment": pay["can_delete"] and not sale["is_deleted"],
                 "can_restore_payment": pay["can_restore"] and not sale["is_deleted"]}
    owes = balance is not None and balance["balance"] > 0
    # Delete Sale and Restore Sale (S4-DEV-07): RIGHTS in app/sales.py
    sale_flags = action_flags(granted, sales.RIGHTS, see_deleted)
    can_delete_sale = sale_flags["can_delete"] and not sale["is_deleted"]
    can_restore_sale = sale_flags["can_restore"] and sale["is_deleted"]
    return render_template(
        "sale.html",
        nav=build_nav(user, modules),
        sale=sale,
        items=items,
        can_view_items=can_view_items,
        products=products,
        on_sale=saleitems.products_on_sale(code) if flags["can_add"] else {},
        see_deleted=see_deleted,
        amount_text=saleitems.amount_text,
        quantity_text=saleitems.quantity_text,
        whole_units=sorted(saleitems.WHOLE_UNITS),
        balance=balance,
        payments=payments.sale_payments(code, with_deleted=see_deleted),
        owes=owes,
        next_orno=payments.next_number() if pay_flags["can_pay"] and owes else None,
        today=today().isoformat(),
        can_delete_sale=can_delete_sale,
        can_restore_sale=can_restore_sale,
        may_restore_sales=sale_flags["can_restore"],  # says in the Delete dialog who can undo it
        **flags,
        **pay_flags,
    )


def item_restore_hint(user):
    """What to tell someone who adds a product whose deleted item is still on the sale. The
    sale has no Inactive tab: Admins see deleted items in the items table."""
    if can_restore(user, saleitems.RIGHTS["delete"]):
        return "Restore that item in the items table instead."
    if user["role_code"] in SEE_DELETED_ROLES:
        return f"Restoring it needs the {saleitems.DELETE_RIGHT_NAME} right."
    return "Ask an admin to restore it."


def paid_more_text(detail):
    """Why an item change that lowers the total below the payments is refused."""
    paid, new_total = detail
    return (f"Payments of {saleitems.amount_text(paid)} are recorded for this sale, "
            f"more than its total would become ({saleitems.amount_text(new_total)}).")


def item_problem(outcome, user):
    """The JSON answer for a refused add, edit or restore: (body, status)."""
    result, detail = outcome["result"], outcome.get("detail")
    if result in (saleitems.SALE_NOT_FOUND, saleitems.NOT_FOUND):
        return jsonify(ok=False, error=SALE_NOT_FOUND if result == saleitems.SALE_NOT_FOUND else ITEM_NOT_FOUND), 404
    if result == saleitems.SALE_DELETED:
        return jsonify(ok=False, error="This sale is deleted, so its items cannot change."), 409
    problems = {
        saleitems.PRODUCT_UNAVAILABLE: ("prodcode", 400, f"Product {detail} is not available. Choose an active product."),
        saleitems.NO_PRICE: ("prodcode", 400, f"This product has no price on the sale's date ({detail}). Add one in Price history first."),
        saleitems.NOT_WHOLE: ("quantity", 400, f"This product is counted per {detail}, so the quantity must be a whole number."),
        saleitems.DUPLICATE: ("prodcode", 409, "This product is already on the sale. Edit that item's quantity instead."),
        saleitems.DELETED_TWIN: ("prodcode", 409, "This sale has a deleted item for this product. " + item_restore_hint(user)),
        saleitems.LINE_TOO_LARGE: ("quantity", 400, "This item would be worth more than 9,999,999,999.99, the most a sale can record."),
        saleitems.SALE_TOO_LARGE: ("quantity", 400, "The sale would total more than 9,999,999,999.99, the most a sale can record."),
    }
    if result == saleitems.PAID_MORE:
        problems[result] = ("quantity", 409, paid_more_text(detail) + " Delete a payment first, or keep a larger quantity.")
    field, status, message = problems[result]
    return jsonify(ok=False, error=message, errors={field: message}), status


@sales_bp.get("/api/sales/<transno>/items/<prodcode>")
@right_required(saleitems.RIGHTS["view"])
def api_get_item(transno, prodcode):
    code = _sale_code(transno)
    if code is None or not sales.TRANSNO_RE.fullmatch(prodcode):
        return jsonify(ok=False, error=ITEM_NOT_FOUND), 404
    try:
        item = saleitems.get_item(code, prodcode.upper())
    except psycopg2.Error:
        current_app.logger.exception("Loading a sale item failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500
    if item is None:
        return jsonify(ok=False, error=ITEM_NOT_FOUND), 404
    return jsonify(ok=True, item=item)


@sales_bp.post("/api/sales/<transno>/items")
@right_required(saleitems.RIGHTS["add"], also=ITEMS_SEEN)
def api_add_item(transno):
    code = _sale_code(transno)
    if code is None:
        return jsonify(ok=False, error=SALE_NOT_FOUND), 404
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, error="Invalid request."), 400
    user = current_user()
    values, errors = saleitems.clean_item(data, creating=True)
    if errors:
        return jsonify(ok=False, error=FIX_FIELDS, errors=errors), 400
    try:
        outcome = saleitems.create_item(code, values, audit_name(user))
    except psycopg2.Error:
        current_app.logger.exception("Adding a sale item failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500
    if outcome["result"] != saleitems.OK:
        return item_problem(outcome, user)
    return jsonify(ok=True, item={"transno": code, "prodcode": values["prodcode"], "quantity": f"{values['quantity']:.2f}"}), 201


@sales_bp.patch("/api/sales/<transno>/items/<prodcode>")
@right_required(saleitems.RIGHTS["edit"], also=ITEMS_SEEN)
def api_edit_item(transno, prodcode):
    code = _sale_code(transno)
    if code is None or not sales.TRANSNO_RE.fullmatch(prodcode):
        return jsonify(ok=False, error=ITEM_NOT_FOUND), 404
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, error="Invalid request."), 400
    user = current_user()
    values, errors = saleitems.clean_item(data, creating=False)
    if errors:
        return jsonify(ok=False, error=FIX_FIELDS, errors=errors), 400
    try:
        outcome = saleitems.update_item(code, prodcode.upper(), values["quantity"], audit_name(user))
    except psycopg2.Error:
        current_app.logger.exception("Editing a sale item failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500
    if outcome["result"] != saleitems.OK:
        return item_problem(outcome, user)
    return jsonify(ok=True, item={"transno": code, "prodcode": prodcode.upper(), "quantity": f"{values['quantity']:.2f}"})


def change_item_deleted(transno, prodcode, deleted):
    """Shared by Delete and Restore. The decorators on each route check who may do it.
    A refused restore says why in "detail"."""
    code = _sale_code(transno)
    if code is None or not sales.TRANSNO_RE.fullmatch(prodcode):
        return jsonify(ok=False, error=ITEM_NOT_FOUND), 404
    product = prodcode.upper()
    try:
        outcome = saleitems.set_item_deleted(code, product, deleted, audit_name(current_user()))
    except psycopg2.Error:
        current_app.logger.exception("Deleting a sale item failed" if deleted else "Restoring a sale item failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500
    result, detail = outcome["result"], outcome.get("detail")
    if result == saleitems.OK:
        return jsonify(ok=True, key=f"{code}/{product}", is_deleted=deleted)
    if result == saleitems.NOT_FOUND:
        return jsonify(ok=False, error=ITEM_NOT_FOUND), 404
    if result == saleitems.ALREADY_DELETED:
        return jsonify(ok=False, error=f"Item {product} of {code} is already deleted."), 409
    if result == saleitems.ALREADY_ACTIVE:
        return jsonify(ok=False, error=f"Item {product} of {code} is already active."), 409
    reasons = {
        saleitems.SALE_DELETED: "The sale is deleted.",
        saleitems.PRODUCT_UNAVAILABLE: f"Product {detail} is deleted. Restore the product first.",
        saleitems.NO_PRICE: f"The product has no price on the sale's date ({detail}) any more.",
        saleitems.NOT_WHOLE: "Its quantity is not a whole number, which this product needs.",
        saleitems.LINE_TOO_LARGE: "It would be worth more than 9,999,999,999.99.",
        saleitems.SALE_TOO_LARGE: "The sale would total more than 9,999,999,999.99.",
        saleitems.PAID_MORE: (paid_more_text(detail) + " Delete a payment first.") if result == saleitems.PAID_MORE else "",
    }
    return jsonify(ok=False, error=f"Item {product} of {code} cannot be {'deleted' if deleted else 'restored'}.",
                   detail=reasons[result]), 409


@sales_bp.delete("/api/sales/<transno>/items/<prodcode>")
@right_required(saleitems.RIGHTS["delete"], also=ITEMS_SEEN)
def api_delete_item(transno, prodcode):
    return change_item_deleted(transno, prodcode, True)


@sales_bp.post("/api/sales/<transno>/items/<prodcode>/restore")
@roles_required(*SEE_DELETED_ROLES)
@right_required(saleitems.RIGHTS["delete"], also=ITEMS_SEEN)
def api_restore_item(transno, prodcode):
    return change_item_deleted(transno, prodcode, False)



# ---- Payments (S4-DEV-03) --------------------------------------------------------------------
# Recording a payment takes Edit Sale and deleting one Delete Sale (RIGHTS in app/payments.py):
# the rights catalogue has no payment rights of its own.

PAYMENT_NOT_FOUND = "Payment not found."


def payment_problem(outcome):
    """The JSON answer for a refused payment: (body, status)."""
    result, detail = outcome["result"], outcome.get("detail")
    if result == payments.SALE_NOT_FOUND:
        return jsonify(ok=False, error=SALE_NOT_FOUND), 404
    if result == payments.SALE_DELETED:
        return jsonify(ok=False, error="This sale is deleted, so it takes no payments."), 409
    if result == payments.NUMBERS_USED_UP:
        return jsonify(ok=False, error="Receipt number OR999999 is taken, so no more numbers can be given. Ask the DB Admin."), 409
    if result == payments.NO_ITEMS:
        return jsonify(ok=False, error="This sale has no items yet, so there is nothing to pay."), 409
    if result == payments.FULLY_PAID:
        return jsonify(ok=False, error="This sale is fully paid."), 409
    field, message = {
        payments.BEFORE_SALE: ("paydate", f"The sale is dated {detail}. A payment cannot be dated before it."),
        payments.MORE_THAN_BALANCE: ("amount", f"The balance is {payments.amount_text(detail)}. A payment cannot be more than that."),
    }[result]
    return jsonify(ok=False, error=message, errors={field: message}), 400


@sales_bp.post("/api/sales/<transno>/payments")
@right_required(payments.RIGHTS["add"])
def api_add_payment(transno):
    code = _sale_code(transno)
    if code is None:
        return jsonify(ok=False, error=SALE_NOT_FOUND), 404
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, error="Invalid request."), 400
    try:
        values, errors = payments.clean_payment(data, today())
        if errors:
            return jsonify(ok=False, error=FIX_FIELDS, errors=errors), 400
        outcome = payments.create_payment(code, values, audit_name(current_user()))
    except psycopg2.Error:
        current_app.logger.exception("Recording a payment failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500
    if outcome["result"] != payments.OK:
        return payment_problem(outcome)
    return jsonify(ok=True, payment={"orno": outcome["orno"], "transno": code, "paydate": values["paydate"].isoformat(),
                                     "amount": f"{values['amount']:.2f}"},
                   balance=f"{outcome['balance']:.2f}"), 201


def change_payment_deleted(transno, orno, deleted):
    """Shared by Delete and Restore. The decorators on each route check who may do it.
    A refused restore says why in "detail"."""
    code = _sale_code(transno)
    if code is None or not sales.TRANSNO_RE.fullmatch(orno):
        return jsonify(ok=False, error=PAYMENT_NOT_FOUND), 404
    receipt = orno.upper()
    try:
        outcome = payments.set_payment_deleted(code, receipt, deleted, audit_name(current_user()))
    except psycopg2.Error:
        current_app.logger.exception("Deleting a payment failed" if deleted else "Restoring a payment failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500
    result, detail = outcome["result"], outcome.get("detail")
    if result == payments.OK:
        return jsonify(ok=True, key=receipt, is_deleted=deleted)
    if result == payments.NOT_FOUND:
        return jsonify(ok=False, error=PAYMENT_NOT_FOUND), 404
    if result == payments.ALREADY_DELETED:
        return jsonify(ok=False, error=f"Payment {receipt} is already deleted."), 409
    if result == payments.ALREADY_ACTIVE:
        return jsonify(ok=False, error=f"Payment {receipt} is already active."), 409
    reasons = {
        payments.SALE_DELETED: "The sale is deleted.",
        payments.NO_ITEMS: "The sale has no items now, so nothing is due.",
        payments.FULLY_PAID: "The sale is fully paid without it.",
        payments.MORE_THAN_BALANCE: f"The balance is {payments.amount_text(detail)} now, less than this payment.",
        payments.BEFORE_SALE: f"It is dated before the sale ({detail}).",
    }
    return jsonify(ok=False, error=f"Payment {receipt} cannot be {'deleted' if deleted else 'restored'}.",
                   detail=reasons[result]), 409


@sales_bp.delete("/api/sales/<transno>/payments/<orno>")
@right_required(payments.RIGHTS["delete"])
def api_delete_payment(transno, orno):
    return change_payment_deleted(transno, orno, True)


@sales_bp.post("/api/sales/<transno>/payments/<orno>/restore")
@roles_required(*SEE_DELETED_ROLES)
@right_required(payments.RIGHTS["delete"])
def api_restore_payment(transno, orno):
    return change_payment_deleted(transno, orno, False)
