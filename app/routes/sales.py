"""Sales screens (Sprint 4): the sales list and the New Sale header (S4-DEV-01).
Line items (S4-DEV-02) and payments (S4-DEV-03) come next."""
import psycopg2
from flask import Blueprint, abort, current_app, jsonify, render_template, request, url_for

from app import sales
from app.audit import audit_name
from app.listing import list_status, parse_date, today
from app.navigation import build_nav, module_access
from app.permissions import action_flags, checks_module_inside, right_required
from app.security import current_user, login_required

sales_bp = Blueprint("sales", __name__)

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

    data = sales.sale_page(q, date_from, date_to, sort, descending, page, status=status, with_status=see_deleted)

    def link(**changes):
        args = {
            "q": q or None,
            "from": date_from.isoformat() if date_from else None,
            "to": date_to.isoformat() if date_to else None,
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
        filtered=bool(q or date_from or date_to),
        sort=sort,
        descending=descending,
        default_status=default_status,
        page_link=page_link,
        sort_link=sort_link,
        status_link=status_link,
        clear_link=link(q=None, **{"from": None, "to": None}, page=None),
        see_deleted=see_deleted,
        amount_text=sales.amount_text,
        form=form,
        **flags,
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
