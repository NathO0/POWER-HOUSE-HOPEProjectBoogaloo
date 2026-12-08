import psycopg2
from flask import Blueprint, abort, current_app, jsonify, render_template, request, url_for

from app.audit import audit_name
from app.customers import (
    CUSTNO_RE,
    DEFAULT_SORT,
    DELETED_DUPLICATE,
    DUPLICATE,
    MAX_ADDRESS,
    MAX_CUSTNO,
    MAX_NAME,
    MAX_SEARCH,
    NOT_FOUND,
    PAY_TERMS,
    SORT_COLUMNS,
    clean_customer,
    create_customer,
    customer_page,
    get_customer,
    update_customer,
)
from app.navigation import build_nav, module_access
from app.permissions import module_required, right_required
from app.security import current_user, login_required


customers_bp = Blueprint("customers", __name__)

NOT_FOUND_MESSAGE = "Customer not found."
FIX_FIELDS = "Please fix the highlighted fields."


@customers_bp.get("/customers")
@login_required
def customer_list():
    user = current_user()
    modules = module_access(user)
    # Anyone holding at least one Customer right may open the list: the rights
    # catalogue has no separate "view customer" right. This is the same rule as
    # the menu and @module_required, computed once and also used for the sidebar.
    module = next((m for m in modules if m["module_code"] == "customer"), None)
    if module is None or not module["accessible"]:
        abort(403)
    granted = {r["perm_code"] for r in module["rights"] if r["granted"]}

    q = request.args.get("q", "").strip()[:MAX_SEARCH]
    sort = request.args.get("sort", DEFAULT_SORT)
    if sort not in SORT_COLUMNS:
        sort = DEFAULT_SORT
    descending = request.args.get("dir") == "desc"
    page = request.args.get("page", 1, type=int)  # anything that is not a number counts as 1

    data = customer_page(q, request.args.get("terms", ""), sort, descending, page)

    def link(**changes):
        """A link to this page that keeps the search, filter and sort. None leaves a value out."""
        args = {
            "q": q or None,
            "terms": data["payterm"],
            "sort": sort if sort != DEFAULT_SORT else None,
            "dir": "desc" if descending else None,
            "page": None,
        }
        args.update(changes)
        return url_for("customers.customer_list", **args)

    def page_link(number):
        return link(page=number if number > 1 else None)

    def sort_link(key):
        # Clicking the column that is sorted ascending flips it to descending
        return link(sort=key if key != DEFAULT_SORT else None, dir="desc" if sort == key and not descending else None, page=None)

    return render_template(
        "customers.html",
        nav=build_nav(user, modules),
        data=data,
        q=q,
        sort=sort,
        descending=descending,
        page_link=page_link,
        sort_link=sort_link,
        clear_link=url_for("customers.customer_list"),
        # The buttons follow the rights. The server checks them again on every save.
        can_add="customers.add" in granted,
        can_edit="customers.edit" in granted,
        form_pay_terms=PAY_TERMS,
        limits={"custno": MAX_CUSTNO, "custname": MAX_NAME, "address": MAX_ADDRESS},
    )


@customers_bp.get("/api/customers/<custno>")
@module_required("customer")
def api_get_customer(custno):
    if not CUSTNO_RE.fullmatch(custno):
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    try:
        customer = get_customer(custno)
    except psycopg2.Error:
        current_app.logger.exception("Loading a customer failed")
        return jsonify(ok=False, error="Server error. Please try again."), 500
    if customer is None:
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    return jsonify(ok=True, customer=customer)


@customers_bp.post("/api/customers")
@right_required("customers.add")
def api_add_customer():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, error="Invalid request."), 400

    values, errors = clean_customer(data, creating=True)
    if errors:
        return jsonify(ok=False, error=FIX_FIELDS, errors=errors), 400

    try:
        result = create_customer(
            values["custno"], values["custname"], values["address"], values["payterm"], audit_name(current_user())
        )
    except psycopg2.Error:
        current_app.logger.exception("Adding a customer failed")
        return jsonify(ok=False, error="Server error. Please try again."), 500

    if result == DUPLICATE:
        message = f"Customer number {values['custno']} already exists."
        return jsonify(ok=False, error=message, errors={"custno": message}), 409
    if result == DELETED_DUPLICATE:
        message = f"Customer number {values['custno']} belongs to a deleted customer."
        return jsonify(ok=False, error=message, errors={"custno": message}), 409
    return jsonify(ok=True, customer=values), 201


@customers_bp.patch("/api/customers/<custno>")
@right_required("customers.edit")
def api_edit_customer(custno):
    if not CUSTNO_RE.fullmatch(custno):
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, error="Invalid request."), 400

    values, errors = clean_customer(data, creating=False)
    if errors:
        return jsonify(ok=False, error=FIX_FIELDS, errors=errors), 400

    try:
        result = update_customer(
            custno, values["custname"], values["address"], values["payterm"], audit_name(current_user())
        )
    except psycopg2.Error:
        current_app.logger.exception("Editing a customer failed")
        return jsonify(ok=False, error="Server error. Please try again."), 500
    if result == NOT_FOUND:
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    return jsonify(ok=True, customer={"custno": custno, **values})
