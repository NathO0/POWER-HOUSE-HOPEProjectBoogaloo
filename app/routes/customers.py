import psycopg2
from flask import Blueprint, abort, current_app, jsonify, render_template, request, url_for

from app.audit import audit_name
from app.customers import (
    ADMIN_DEFAULT_STATUS,
    ALREADY_ACTIVE,
    ALREADY_DELETED,
    CUSTNO_RE,
    DEFAULT_SORT,
    DELETED_DUPLICATE,
    DUPLICATE,
    HAS_SALES,
    MAX_ADDRESS,
    MAX_CUSTNO,
    MAX_NAME,
    MAX_SEARCH,
    NOT_FOUND,
    PAY_TERMS,
    SEE_DELETED_ROLES,
    SORT_COLUMNS,
    STATUSES,
    clean_customer,
    create_customer,
    customer_page,
    get_customer,
    set_customer_deleted,
    update_customer,
)
from app.navigation import build_nav, module_access
from app.permissions import has_right, module_required, right_required, roles_required
from app.security import current_user, login_required


customers_bp = Blueprint("customers", __name__)

NOT_FOUND_MESSAGE = "Customer not found."
FIX_FIELDS = "Please fix the highlighted fields."


def can_restore(user):
    """Restoring undoes a delete, so it takes the Delete Customer right. It also
    needs a role that can see deleted customers (guide 3.3), because the Restore
    button lives on the Inactive and All tabs."""
    return user["role_code"] in SEE_DELETED_ROLES and has_right("customers.delete")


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

    # Admins and Superadmins see deleted customers under the status tabs. Everyone
    # else only ever gets the active ones, whatever the address says.
    see_deleted = user["role_code"] in SEE_DELETED_ROLES
    default_status = ADMIN_DEFAULT_STATUS if see_deleted else "active"
    status = request.args.get("status", default_status)
    if not see_deleted or status not in STATUSES:
        status = default_status

    q = request.args.get("q", "").strip()[:MAX_SEARCH]
    sort = request.args.get("sort", DEFAULT_SORT)
    if sort not in SORT_COLUMNS:
        sort = DEFAULT_SORT
    descending = request.args.get("dir") == "desc"
    page = request.args.get("page", 1, type=int)  # anything that is not a number counts as 1

    data = customer_page(
        q, request.args.get("terms", ""), sort, descending, page, status=status, with_status=see_deleted
    )

    def link(**changes):
        """A link to this page that keeps the search, filter, tab and sort. None leaves a value out."""
        args = {
            "q": q or None,
            "terms": data["payterm"],
            "status": data["status"] if data["status"] != default_status else None,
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

    def status_link(key):
        return link(status=key if key != default_status else None, page=None)

    can_delete = "customers.delete" in granted
    return render_template(
        "customers.html",
        nav=build_nav(user, modules),
        data=data,
        q=q,
        sort=sort,
        descending=descending,
        default_status=default_status,
        page_link=page_link,
        sort_link=sort_link,
        status_link=status_link,
        clear_link=link(q=None, terms=None, page=None),
        see_deleted=see_deleted,
        # The buttons follow the rights. The server checks them again on every save.
        can_add="customers.add" in granted,
        can_edit="customers.edit" in granted,
        can_delete=can_delete,
        can_restore=see_deleted and can_delete,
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

    user = current_user()
    try:
        result = create_customer(
            values["custno"], values["custname"], values["address"], values["payterm"], audit_name(user)
        )
    except psycopg2.Error:
        current_app.logger.exception("Adding a customer failed")
        return jsonify(ok=False, error="Server error. Please try again."), 500

    if result == DUPLICATE:
        message = f"Customer number {values['custno']} already exists."
        return jsonify(ok=False, error=message, errors={"custno": message}), 409
    if result == DELETED_DUPLICATE:
        where = "Restore it from the Inactive tab." if can_restore(user) else "Ask an admin to restore it."
        message = f"Customer number {values['custno']} belongs to a deleted customer. {where}"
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


def change_deleted(custno, deleted):
    """Shared by Delete and Restore. The decorators on each route check who may do it."""
    if not CUSTNO_RE.fullmatch(custno):
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    try:
        outcome = set_customer_deleted(custno, deleted, audit_name(current_user()))
    except psycopg2.Error:
        current_app.logger.exception("Deleting a customer failed" if deleted else "Restoring a customer failed")
        return jsonify(ok=False, error="Server error. Please try again."), 500

    result = outcome["result"]
    if result == NOT_FOUND:
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    if result == ALREADY_DELETED:
        return jsonify(ok=False, error=f"Customer {custno} is already deleted."), 409
    if result == ALREADY_ACTIVE:
        return jsonify(ok=False, error=f"Customer {custno} is already active."), 409
    if result == HAS_SALES:
        # 409 Conflict, not 500: nothing is broken, the customer still has sales
        return jsonify(
            ok=False,
            error=f"Customer {custno} cannot be deleted while it has sales.",
            detail=outcome["detail"],
        ), 409
    return jsonify(ok=True, custno=custno, is_deleted=deleted)


@customers_bp.delete("/api/customers/<custno>")
@right_required("customers.delete")
def api_delete_customer(custno):
    return change_deleted(custno, True)


@customers_bp.post("/api/customers/<custno>/restore")
@roles_required(*SEE_DELETED_ROLES)
@right_required("customers.delete")
def api_restore_customer(custno):
    return change_deleted(custno, False)
