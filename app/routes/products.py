import psycopg2
from flask import Blueprint, abort, current_app, jsonify, render_template, request, url_for

from app.audit import audit_name
from app.listing import SEE_DELETED_ROLES, list_status
from app.navigation import build_nav, module_access
from app.permissions import action_flags, checks_module_inside, module_required, right_required, roles_required
from app.products import (
    DEFAULT_SORT,
    DELETE_RIGHT_NAME,
    DELETED_DUPLICATE,
    DUPLICATE,
    MAX_DESCRIPTION,
    MAX_PRODCODE,
    MAX_SEARCH,
    NOT_FOUND,
    PRODCODE_RE,
    RIGHTS,
    SORT_COLUMNS,
    UNIT_NAMES,
    UNITS,
    clean_product,
    product_detail,
    create_product,
    get_product,
    product_page,
    set_product_deleted,
    update_product,
)
from app.prices import RIGHTS as PRICE_RIGHTS
from app.prices import price_page
from app.records import change_response, restore_hint
from app.security import current_user, login_required


products_bp = Blueprint("products", __name__)

NOT_FOUND_MESSAGE = "Product not found."
RECENT_PRICES = 5  # prices shown on the product page
FIX_FIELDS = "Please fix the highlighted fields."


@products_bp.get("/products")
@login_required
@checks_module_inside("product")
def product_list():
    user = current_user()
    modules = module_access(user)
    # Anyone holding at least one Product right may open the list: the rights
    # catalogue has no separate "view product" right. Same rule as the menu and
    # @module_required, computed once and also used for the sidebar.
    module = next((m for m in modules if m["module_code"] == "product"), None)
    if module is None or not module["accessible"]:
        abort(403)
    granted = {r["perm_code"] for r in module["rights"] if r["granted"]}

    # Admins and Superadmins see deleted products under the status tabs. Everyone
    # else only ever gets the active ones, whatever the address says.
    status, default_status, see_deleted = list_status(user["role_code"], request.args.get("status"))

    q = request.args.get("q", "").strip()[:MAX_SEARCH]
    sort = request.args.get("sort", DEFAULT_SORT)
    if sort not in SORT_COLUMNS:
        sort = DEFAULT_SORT
    descending = request.args.get("dir") == "desc"
    page = request.args.get("page", 1, type=int)  # anything that is not a number counts as 1

    data = product_page(
        q, request.args.get("unit", ""), sort, descending, page, status=status, with_status=see_deleted
    )

    def link(**changes):
        """A link to this page that keeps the search, filter, tab and sort. None leaves a value out."""
        args = {
            "q": q or None,
            "unit": data["unit"],
            "status": data["status"] if data["status"] != default_status else None,
            "sort": sort if sort != DEFAULT_SORT else None,
            "dir": "desc" if descending else None,
            "page": None,
        }
        args.update(changes)
        return url_for("products.product_list", **args)

    def page_link(number):
        return link(page=number if number > 1 else None)

    def sort_link(key):
        # Clicking the column that is sorted ascending flips it to descending
        return link(sort=key if key != DEFAULT_SORT else None, dir="desc" if sort == key and not descending else None, page=None)

    def status_link(key):
        return link(status=key if key != default_status else None, page=None)

    return render_template(
        "products.html",
        nav=build_nav(user, modules),
        data=data,
        q=q,
        sort=sort,
        descending=descending,
        default_status=default_status,
        page_link=page_link,
        sort_link=sort_link,
        status_link=status_link,
        clear_link=link(q=None, unit=None, page=None),
        see_deleted=see_deleted,
        unit_names=UNIT_NAMES,
        # The buttons follow the rights (RIGHTS in app/products.py), and the routes
        # below check the same rights again on every save.
        **action_flags(granted, RIGHTS, see_deleted),
        form_units=UNITS,
        limits={"prodcode": MAX_PRODCODE, "description": MAX_DESCRIPTION},
    )


@products_bp.get("/products/<prodcode>")
@login_required
@checks_module_inside("product")
def product_view(prodcode):
    """One product with its current price (S2-DEV-08). Users cannot open a deleted product."""
    user = current_user()
    modules = module_access(user)
    module = next((m for m in modules if m["module_code"] == "product"), None)
    if module is None or not module["accessible"]:
        abort(403)
    granted = {r["perm_code"] for r in module["rights"] if r["granted"]}
    see_deleted = user["role_code"] in SEE_DELETED_ROLES

    code = prodcode.upper()
    if not PRODCODE_RE.fullmatch(code):
        abort(404)
    product = product_detail(code, with_deleted=see_deleted)
    if product is None:
        abort(404)

    # The latest prices, newest date first. The full list is on the price history page.
    recent = price_page("", code, "effdate", True, 1, page_size=RECENT_PRICES)
    price_flags = action_flags(granted, PRICE_RIGHTS, see_deleted)
    return render_template(
        "product.html",
        nav=build_nav(user, modules),
        product=product,
        recent=recent,
        see_deleted=see_deleted,
        unit_names=UNIT_NAMES,
        **action_flags(granted, RIGHTS, see_deleted),
        can_add_price=price_flags["can_add"] and not product["is_deleted"],
        form_units=UNITS,
        limits={"prodcode": MAX_PRODCODE, "description": MAX_DESCRIPTION},
    )


@products_bp.get("/api/products/<prodcode>")
@module_required("product")
def api_get_product(prodcode):
    if not PRODCODE_RE.fullmatch(prodcode):
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    try:
        product = get_product(prodcode)
    except psycopg2.Error:
        current_app.logger.exception("Loading a product failed")
        return jsonify(ok=False, error="Server error. Please try again."), 500
    if product is None:
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    return jsonify(ok=True, product=product)


@products_bp.post("/api/products")
@right_required(RIGHTS["add"])
def api_add_product():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, error="Invalid request."), 400

    values, errors = clean_product(data, creating=True)
    if errors:
        return jsonify(ok=False, error=FIX_FIELDS, errors=errors), 400

    user = current_user()
    try:
        result = create_product(values["prodcode"], values["description"], values["unit"], audit_name(user))
    except psycopg2.Error:
        current_app.logger.exception("Adding a product failed")
        return jsonify(ok=False, error="Server error. Please try again."), 500

    if result == DUPLICATE:
        message = f"Product code {values['prodcode']} already exists."
        return jsonify(ok=False, error=message, errors={"prodcode": message}), 409
    if result == DELETED_DUPLICATE:
        where = restore_hint(user, RIGHTS["delete"], DELETE_RIGHT_NAME)
        message = f"Product code {values['prodcode']} belongs to a deleted product. {where}"
        return jsonify(ok=False, error=message, errors={"prodcode": message}), 409
    return jsonify(ok=True, product=values), 201


@products_bp.patch("/api/products/<prodcode>")
@right_required(RIGHTS["edit"])
def api_edit_product(prodcode):
    if not PRODCODE_RE.fullmatch(prodcode):
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, error="Invalid request."), 400

    values, errors = clean_product(data, creating=False)
    if errors:
        return jsonify(ok=False, error=FIX_FIELDS, errors=errors), 400

    try:
        result = update_product(prodcode, values["description"], values["unit"], audit_name(current_user()))
    except psycopg2.Error:
        current_app.logger.exception("Editing a product failed")
        return jsonify(ok=False, error="Server error. Please try again."), 500
    if result == NOT_FOUND:
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    return jsonify(ok=True, product={"prodcode": prodcode, **values})


def change_deleted(prodcode, deleted):
    """Shared by Delete and Restore. The decorators on each route check who may do it."""
    if not PRODCODE_RE.fullmatch(prodcode):
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    try:
        outcome = set_product_deleted(prodcode, deleted, audit_name(current_user()))
    except psycopg2.Error:
        current_app.logger.exception("Deleting a product failed" if deleted else "Restoring a product failed")
        return jsonify(ok=False, error="Server error. Please try again."), 500
    return change_response(
        outcome, "Product", prodcode,
        f"Product {prodcode} cannot be deleted while it still has sale lines or prices.",
    )


@products_bp.delete("/api/products/<prodcode>")
@right_required(RIGHTS["delete"])
def api_delete_product(prodcode):
    return change_deleted(prodcode, True)


@products_bp.post("/api/products/<prodcode>/restore")
@roles_required(*SEE_DELETED_ROLES)
@right_required(RIGHTS["delete"])
def api_restore_product(prodcode):
    return change_deleted(prodcode, False)
