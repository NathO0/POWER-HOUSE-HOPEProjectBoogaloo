"""The Audit Log page (S4-DEV-08): every add, edit, delete, restore and rights change, newest
first, for the Superadmin only (the DB Admin's rule, S4-DBA-04). Admins and users get 403,
and the menu shows them no link."""
from flask import Blueprint, render_template, request, url_for

from app import auditlog
from app.listing import parse_date
from app.navigation import build_nav, module_access
from app.permissions import roles_required
from app.security import current_user

audit_bp = Blueprint("audit", __name__)

AUDIT_ROLES = ("superadmin",)


@audit_bp.get("/audit-log")
@roles_required(*AUDIT_ROLES)
def audit_log():
    user = current_user()
    tables = auditlog.table_choices()
    problems = []

    # Filters: a value the page does not offer is ignored
    table = request.args.get("table", "")
    table = table if table in dict(tables) else ""
    action = request.args.get("action", "").upper()
    action = action if action in auditlog.ACTIONS else ""
    by = request.args.get("by", "").strip()[:auditlog.MAX_TEXT]
    q = request.args.get("q", "").strip()[:auditlog.MAX_TEXT]
    raw_from, raw_to = request.args.get("from", ""), request.args.get("to", "")
    date_from, date_to = parse_date(raw_from), parse_date(raw_to)
    for name, raw, parsed in (("From", raw_from, date_from), ("To", raw_to, date_to)):
        if raw.strip() and parsed is None:
            problems.append(f"{name} is not a real date, so it is left open.")
    if date_from and date_to and date_from > date_to:
        date_from, date_to = date_to, date_from  # a reversed range still means the same days
    page = request.args.get("page", 1, type=int)

    data = auditlog.search(table, action, by, q, date_from, date_to, page)

    def link(**changes):
        args = {"table": table or None, "action": action or None, "by": by or None, "q": q or None,
                "from": date_from.isoformat() if date_from else None, "to": date_to.isoformat() if date_to else None,
                "page": None}
        args.update(changes)
        return url_for("audit.audit_log", **args)

    return render_template(
        "audit_log.html",
        nav=build_nav(user, module_access(user)),
        data=data,
        tables=tables,
        actions=auditlog.ACTIONS,
        table=table,
        action=action,
        by=by,
        q=q,
        date_from=date_from,
        date_to=date_to,
        problems=problems,
        filtered=bool(table or action or by or q or date_from or date_to),
        clear_link=url_for("audit.audit_log"),
        page_link=lambda number: link(page=number if number > 1 else None),
    )
