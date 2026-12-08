from functools import wraps

from flask import abort, jsonify, request

from app.navigation import module_access
from app.rights import granted_codes
from app.security import current_user, login_required

# Salary (S3-DEV-08). Only View Job History may see a salary, anywhere: the job history
# screen and its record API, the job timeline on the profile, and any later report or
# export that shows one (S3-TST-04: "Any export or report: no salary"). Mark every route
# that answers with salaries, so `flask rights` can check it (see shows_salary below).
SALARY_RIGHT = "hr.jhView"


def can_view_salary(granted):
    """True when this set of right codes lets the person see salaries."""
    return SALARY_RIGHT in granted


def shows_salary(view):
    """Marks a route whose answer holds salaries. `flask rights` fails unless the same
    route checks View Job History itself, with @right_required(SALARY_RIGHT).
    Put it straight under the @blueprint.get(...) line, above the right check."""
    view.shows_salary = True
    return view


def shows_salary_when_allowed(view):
    """Marks a page that adds salaries only for View Job History, checked in its own code
    with can_view_salary() (the profile's job timeline). It checks nothing itself:
    `flask rights` lists these pages so a reviewer knows where to look."""
    view.shows_salary_inside = True
    return view


# Which roles each role may see, edit and block on the User Management screen.
# An Admin manages Users only, so Admin and Superadmin accounts are hidden from them.
MANAGEABLE_ROLES = {
    "superadmin": ("user", "admin", "superadmin"),
    "admin": ("user",),
}


# Whose rights each role may set in the Rights dialog. Superadmins hold every right,
# so they have no dialog, and nobody can change a superadmin's rights.
RIGHTS_TARGET_ROLES = {
    "superadmin": ("user", "admin"),
    "admin": ("user",),
}


def rights_target_roles(role_code):
    """Roles whose rights this role may set. Empty for roles with no access."""
    return RIGHTS_TARGET_ROLES.get(role_code, ())


def manageable_roles(role_code):
    """Roles this role may manage. Empty for roles with no access."""
    return MANAGEABLE_ROLES.get(role_code, ())


def roles_required(*roles):
    """Allow only these roles, on top of being signed in.

    This runs on the server, so hiding a button is never the only protection.
    """

    def decorator(view):
        @login_required
        @wraps(view)
        def wrapped(*args, **kwargs):
            if current_user()["role_code"] not in roles:
                if request.path.startswith("/api/"):
                    return jsonify(ok=False, error="You do not have access to this."), 403
                abort(403)
            return view(*args, **kwargs)

        wrapped.required_roles = roles  # read by `flask rights` (app/cli.py)
        return wrapped

    return decorator


def has_right(perm_code):
    """True if the signed-in person may do this action. Superadmins hold every right."""
    user = current_user()
    if user is None:
        return False
    if user["role_code"] == "superadmin":
        return True
    return perm_code in granted_codes(user["user_id"])


def right_required(perm_code, also=()):
    """Allow only people who hold this right, on top of being signed in.

    Like roles_required, this runs on the server. Pages and buttons should also
    follow the rights, but hiding a button is never the only protection.

    also names rights that are needed as well (S4-DEV-07): adding, editing and
    deleting a sale's items also need View Sale Details, as the Rights dialog says.
    """
    also = tuple(also)

    def decorator(view):
        @login_required
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not has_right(perm_code) or not all(has_right(code) for code in also):
                if request.path.startswith("/api/"):
                    return jsonify(ok=False, error="You do not have this right."), 403
                abort(403)
            return view(*args, **kwargs)

        wrapped.required_right = perm_code  # read by `flask rights` (app/cli.py)
        wrapped.also_required = also
        return wrapped

    return decorator


def has_module_access(module_code):
    """True if the signed-in person holds at least one right in this module.

    Superadmins hold every right. A module that does not exist is never accessible.
    """
    user = current_user()
    if user is None:
        return False
    return any(m["accessible"] for m in module_access(user) if m["module_code"] == module_code)


def module_required(module_code):
    """Allow only people who hold at least one right in this module. Use it on a
    module's screens, and add @right_required on the actions inside them."""

    def decorator(view):
        @login_required
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not has_module_access(module_code):
                if request.path.startswith("/api/"):
                    return jsonify(ok=False, error="You do not have access to this module."), 403
                abort(403)
            return view(*args, **kwargs)

        wrapped.required_module = module_code  # read by `flask rights` (app/cli.py)
        return wrapped

    return decorator


def action_flags(granted, rights, see_deleted):
    """The can_add, can_edit, can_delete and can_restore flags a screen's buttons follow.

    rights is the module's RIGHTS table (for example app.customers.RIGHTS), the same
    table its routes pass to @right_required, so a button and the server check can
    never ask for different rights. granted is the set of codes the person holds.
    Restore takes the Delete right and a role that can see deleted records.
    An action missing from the table (a screen still being built) is off.
    """
    def holds(action):
        return action in rights and rights[action] in granted

    return {
        "can_add": holds("add"),
        "can_edit": holds("edit"),
        "can_delete": holds("delete"),
        "can_restore": see_deleted and holds("delete"),
    }


def checks_module_inside(module_code):
    """Marks a page that checks module access in its own code (to reuse the result
    for the sidebar) rather than through @module_required, so `flask rights` can see
    the check. It does not check anything itself: the page must call module_access()
    and abort(403) as the list pages do."""

    def decorator(view):
        view.required_module = module_code
        return view

    return decorator
