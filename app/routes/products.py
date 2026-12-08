from flask import Blueprint, abort, render_template, request, url_for

from app.listing import list_status
from app.navigation import build_nav, module_access
from app.products import DEFAULT_SORT, MAX_SEARCH, SORT_COLUMNS, UNIT_NAMES, product_page
from app.security import current_user, login_required


products_bp = Blueprint("products", __name__)


@products_bp.get("/products")
@login_required
def product_list():
    user = current_user()
    modules = module_access(user)
    # Anyone holding at least one Product right may open the list: the rights
    # catalogue has no separate "view product" right. Same rule as the menu and
    # @module_required, computed once and also used for the sidebar.
    module = next((m for m in modules if m["module_code"] == "product"), None)
    if module is None or not module["accessible"]:
        abort(403)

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
    )
