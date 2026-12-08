import psycopg2
from flask import Blueprint, abort, current_app, jsonify, render_template, request, url_for

from app.audit import audit_name
from app.listing import SEE_DELETED_ROLES, list_status
from app.navigation import build_nav, module_access
from app.permissions import module_required, right_required, roles_required
from app.prices import (
    ALREADY_ACTIVE,
    ALREADY_DELETED,
    DEFAULT_SORT,
    DELETED_DUPLICATE,
    DUPLICATE,
    MAX_SEARCH,
    NOT_FOUND,
    PRODUCT_DELETED,
    PRODUCT_NOT_FOUND,
    SORT_COLUMNS,
    USED_BY_SALES,
    WOULD_REPRICE_SALES,
    clean_price,
    create_price,
    describe_sales,
    get_price,
    parse_date,
    price_page,
    product_choices,
    product_summary,
    set_price_deleted,
    today,
    update_price,
)
from app.products import PRODCODE_RE, UNIT_NAMES
from app.records import restore_hint
from app.security import current_user, login_required


prices_bp = Blueprint("prices", __name__)

NOT_FOUND_MESSAGE = "Price not found."
FIX_FIELDS = "Please fix the highlighted fields."
SERVER_ERROR = "Server error. Please try again."


@prices_bp.get("/prices")
@login_required
def price_list():
    user = current_user()
    modules = module_access(user)
    # Price history is part of the Product module: any Product right opens it
    module = next((m for m in modules if m["module_code"] == "product"), None)
    if module is None or not module["accessible"]:
        abort(403)
    granted = {r["perm_code"] for r in module["rights"] if r["granted"]}
    status, default_status, see_deleted = list_status(user["role_code"], request.args.get("status"))

    # ?product=CODE shows one product's history. Users cannot open a deleted product's.
    product = None
    code = request.args.get("product", "").strip().upper()
    if code:
        if not PRODCODE_RE.fullmatch(code):
            abort(404)
        product = product_summary(code, with_deleted=see_deleted)
        if product is None:
            abort(404)

    q = "" if product else request.args.get("q", "").strip()[:MAX_SEARCH]
    sort = request.args.get("sort", DEFAULT_SORT)
    if sort not in SORT_COLUMNS:
        sort = DEFAULT_SORT
    descending = request.args.get("dir") == "desc"
    page = request.args.get("page", 1, type=int)

    data = price_page(
        q, product["prodcode"] if product else None, sort, descending, page,
        status=status, with_status=see_deleted,
    )

    def link(**changes):
        args = {
            "product": product["prodcode"] if product else None,
            "q": q or None,
            "status": data["status"] if data["status"] != default_status else None,
            "sort": sort if sort != DEFAULT_SORT else None,
            "dir": "desc" if descending else None,
            "page": None,
        }
        args.update(changes)
        return url_for("prices.price_list", **args)

    def page_link(number):
        return link(page=number if number > 1 else None)

    def sort_link(key):
        return link(sort=key if key != DEFAULT_SORT else None, dir="desc" if sort == key and not descending else None, page=None)

    def status_link(key):
        return link(status=key if key != default_status else None, page=None)

    product_is_active = product is None or not product["is_deleted"]
    can_add = "products.priceAdd" in granted and product_is_active
    return render_template(
        "prices.html",
        nav=build_nav(user, modules),
        data=data,
        product=product,
        q=q,
        sort=sort,
        descending=descending,
        default_status=default_status,
        page_link=page_link,
        sort_link=sort_link,
        status_link=status_link,
        clear_link=link(q=None, page=None),
        see_deleted=see_deleted,
        unit_names=UNIT_NAMES,
        # The buttons follow the rights. The server checks them again on every save.
        can_add=can_add,
        can_edit="products.priceEdit" in granted and product_is_active,
        can_delete="products.priceDelete" in granted and product_is_active,
        can_restore=see_deleted and "products.priceDelete" in granted and product_is_active,
        choices=product_choices() if can_add and product is None else [],
        today=today().isoformat() if can_add else None,
    )


def _key_from_url(prodcode, effdate):
    """(code, date) from the address, or None when either is malformed."""
    code = prodcode.upper()
    day = parse_date(effdate)
    if not PRODCODE_RE.fullmatch(code) or day is None:
        return None
    return code, day


@prices_bp.get("/api/prices/<prodcode>/<effdate>")
@module_required("product")
def api_get_price(prodcode, effdate):
    key = _key_from_url(prodcode, effdate)
    if key is None:
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    try:
        price = get_price(*key)
    except psycopg2.Error:
        current_app.logger.exception("Loading a price failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500
    if price is None:
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    return jsonify(ok=True, price=price)


def _taken_date_answer(result, user, code, day):
    """The 409 for a date that another price of this product already holds."""
    if result == DUPLICATE:
        message = f"Product {code} already has a price dated {day}. Edit that price instead."
    else:
        message = f"A deleted price of product {code} is dated {day}. " + restore_hint(user, "products.priceDelete", "Delete Price")
    return jsonify(ok=False, error=message, errors={"effdate": message}), 409


@prices_bp.post("/api/prices")
@right_required("products.priceAdd")
def api_add_price():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, error="Invalid request."), 400
    values, errors = clean_price(data, creating=True)
    if errors:
        return jsonify(ok=False, error=FIX_FIELDS, errors=errors), 400

    user = current_user()
    code, day, amount = values["prodcode"], values["effdate"], values["unitprice"]
    try:
        outcome = create_price(code, day, amount, audit_name(user))
    except psycopg2.Error:
        current_app.logger.exception("Adding a price failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500

    result = outcome["result"]
    if result == PRODUCT_NOT_FOUND:
        return jsonify(ok=False, error=FIX_FIELDS, errors={"prodcode": "Choose a product from the list."}), 400
    if result == PRODUCT_DELETED:
        message = f"Product {code} is deleted. Restore it before adding prices."
        return jsonify(ok=False, error=message, errors={"prodcode": message}), 409
    if result in (DUPLICATE, DELETED_DUPLICATE):
        return _taken_date_answer(result, user, code, day)
    if result == WOULD_REPRICE_SALES:
        sales = outcome["sales"]
        message = (
            f"{describe_sales(sales)} would take this price, and their amounts would change. "
            f"Use a date after {sales['last']}."
        )
        return jsonify(ok=False, error=message, errors={"effdate": message}), 409
    price = {"prodcode": code, "effdate": day.isoformat(), "unitprice": f"{amount:.2f}"}
    return jsonify(ok=True, price=price), 201


@prices_bp.patch("/api/prices/<prodcode>/<effdate>")
@right_required("products.priceEdit")
def api_edit_price(prodcode, effdate):
    key = _key_from_url(prodcode, effdate)
    if key is None:
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, error="Invalid request."), 400
    values, errors = clean_price(data, creating=False)
    if errors:
        return jsonify(ok=False, error=FIX_FIELDS, errors=errors), 400

    user = current_user()
    code, day = key
    new_day, amount = values["effdate"], values["unitprice"]
    try:
        outcome = update_price(code, day, new_day, amount, audit_name(user))
    except psycopg2.Error:
        current_app.logger.exception("Editing a price failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500

    result = outcome["result"]
    if result == NOT_FOUND:
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    if result == PRODUCT_DELETED:
        return jsonify(ok=False, error=f"Product {code} is deleted. Restore it before changing its prices."), 409
    if result in (DUPLICATE, DELETED_DUPLICATE):
        return _taken_date_answer(result, user, code, new_day)
    if result == USED_BY_SALES:
        message = (
            f"This price is used by {describe_sales(outcome['sales'])}, so it cannot be changed. "
            "Add a new price with a later date instead."
        )
        return jsonify(ok=False, error=message), 409
    if result == WOULD_REPRICE_SALES:
        sales = outcome["sales"]
        message = (
            f"From that date it would apply to {describe_sales(sales)}, and their amounts would change. "
            f"Use a date after {sales['last']}."
        )
        return jsonify(ok=False, error=message, errors={"effdate": message}), 409
    price = {"prodcode": code, "effdate": new_day.isoformat(), "unitprice": f"{amount:.2f}"}
    return jsonify(ok=True, price=price)


def change_deleted(prodcode, effdate, deleted):
    """Shared by Delete and Restore. The decorators on each route check who may do it."""
    key = _key_from_url(prodcode, effdate)
    if key is None:
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    code, day = key
    try:
        outcome = set_price_deleted(code, day, deleted, audit_name(current_user()))
    except psycopg2.Error:
        current_app.logger.exception("Deleting a price failed" if deleted else "Restoring a price failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500

    result = outcome["result"]
    label = f"The price of {code} from {day}"
    if result == NOT_FOUND:
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    if result == ALREADY_DELETED:
        return jsonify(ok=False, error=f"{label} is already deleted."), 409
    if result == ALREADY_ACTIVE:
        return jsonify(ok=False, error=f"{label} is already active."), 409
    if result == PRODUCT_DELETED:
        return jsonify(ok=False, error=f"Product {code} is deleted. Restore the product first."), 409
    if result == USED_BY_SALES:
        return jsonify(
            ok=False,
            error=f"{label} cannot be deleted.",
            detail=f"It is used by {describe_sales(outcome['sales'])}, and deleting it would change their amounts.",
        ), 409
    if result == WOULD_REPRICE_SALES:
        return jsonify(
            ok=False,
            error=f"{label} cannot be restored.",
            detail=f"{describe_sales(outcome['sales'])} would take it, and their amounts would change.",
        ), 409
    return jsonify(ok=True, prodcode=code, effdate=day.isoformat(), is_deleted=deleted)


@prices_bp.delete("/api/prices/<prodcode>/<effdate>")
@right_required("products.priceDelete")
def api_delete_price(prodcode, effdate):
    return change_deleted(prodcode, effdate, True)


@prices_bp.post("/api/prices/<prodcode>/<effdate>/restore")
@roles_required(*SEE_DELETED_ROLES)
@right_required("products.priceDelete")
def api_restore_price(prodcode, effdate):
    return change_deleted(prodcode, effdate, False)
