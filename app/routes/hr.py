"""Human Resources screens (Sprint 3): departments (S3-DEV-01), jobs (S3-DEV-02), the
employee list (S3-DEV-03), the employee form (S3-DEV-04), and employee delete, restore
and separation date (S3-DEV-05)."""
import datetime

import psycopg2
from flask import Blueprint, abort, current_app, jsonify, render_template, request, url_for

from app.audit import audit_name
from app import employees, jobs
from app.departments import (
    DEFAULT_SORT,
    DELETE_RIGHT_NAME,
    DELETED_DUPLICATE,
    DEPTCODE_RE,
    DUPLICATE,
    MAX_DEPTCODE,
    MAX_DEPTNAME,
    MAX_SEARCH,
    NOT_FOUND,
    RIGHTS,
    SORT_COLUMNS,
    clean_department,
    create_department,
    department_page,
    get_department,
    set_department_deleted,
    update_department,
)
from app.listing import SEE_DELETED_ROLES, list_status, today
from app.navigation import build_nav, module_access
from app.permissions import action_flags, checks_module_inside, module_required, right_required, roles_required
from app.records import change_response, restore_hint
from app.security import current_user, login_required


hr_bp = Blueprint("hr", __name__)

# The HR sub-menu: (endpoint, label). Add each HR screen here when it is built.
# Employees come first: the HR tile opens that list (MODULE_SCREENS in app/navigation.py).
HR_SCREENS = [
    ("hr.employee_list", "Employees"),
    ("hr.department_list", "Departments"),
    ("hr.job_list", "Jobs"),
]

NOT_FOUND_MESSAGE = "Department not found."
FIX_FIELDS = "Please fix the highlighted fields."
SERVER_ERROR = "Server error. Please try again."


@hr_bp.get("/hr/departments")
@login_required
@checks_module_inside("hr")
def department_list():
    user = current_user()
    modules = module_access(user)
    # Any HR right opens the HR screens: the catalogue has no separate "view" rights
    module = next((m for m in modules if m["module_code"] == "hr"), None)
    if module is None or not module["accessible"]:
        abort(403)
    granted = {r["perm_code"] for r in module["rights"] if r["granted"]}
    status, default_status, see_deleted = list_status(user["role_code"], request.args.get("status"))

    q = request.args.get("q", "").strip()[:MAX_SEARCH]
    sort = request.args.get("sort", DEFAULT_SORT)
    if sort not in SORT_COLUMNS:
        sort = DEFAULT_SORT
    descending = request.args.get("dir") == "desc"
    page = request.args.get("page", 1, type=int)

    data = department_page(q, sort, descending, page, status=status, with_status=see_deleted)

    def link(**changes):
        args = {
            "q": q or None,
            "status": data["status"] if data["status"] != default_status else None,
            "sort": sort if sort != DEFAULT_SORT else None,
            "dir": "desc" if descending else None,
            "page": None,
        }
        args.update(changes)
        return url_for("hr.department_list", **args)

    def page_link(number):
        return link(page=number if number > 1 else None)

    def sort_link(key):
        return link(sort=key if key != DEFAULT_SORT else None, dir="desc" if sort == key and not descending else None, page=None)

    def status_link(key):
        return link(status=key if key != default_status else None, page=None)

    return render_template(
        "departments.html",
        nav=build_nav(user, modules),
        hr_screens=HR_SCREENS,
        data=data,
        q=q,
        sort=sort,
        descending=descending,
        default_status=default_status,
        page_link=page_link,
        sort_link=sort_link,
        status_link=status_link,
        clear_link=link(q=None, page=None),
        see_deleted=see_deleted,
        # The buttons follow the rights (RIGHTS in app/departments.py), and the routes
        # below check the same rights again on every save.
        **action_flags(granted, RIGHTS, see_deleted),
        limits={"deptcode": MAX_DEPTCODE, "deptname": MAX_DEPTNAME},
    )


@hr_bp.get("/api/departments/<deptcode>")
@module_required("hr")
def api_get_department(deptcode):
    if not DEPTCODE_RE.fullmatch(deptcode):
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    try:
        department = get_department(deptcode.upper())
    except psycopg2.Error:
        current_app.logger.exception("Loading a department failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500
    if department is None:
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    return jsonify(ok=True, department=department)


@hr_bp.post("/api/departments")
@right_required(RIGHTS["add"])
def api_add_department():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, error="Invalid request."), 400
    values, errors = clean_department(data, creating=True)
    if errors:
        return jsonify(ok=False, error=FIX_FIELDS, errors=errors), 400

    user = current_user()
    try:
        result = create_department(values["deptcode"], values["deptname"], audit_name(user))
    except psycopg2.Error:
        current_app.logger.exception("Adding a department failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500

    if result == DUPLICATE:
        message = f"Department code {values['deptcode']} already exists."
        return jsonify(ok=False, error=message, errors={"deptcode": message}), 409
    if result == DELETED_DUPLICATE:
        message = f"Department code {values['deptcode']} belongs to a deleted department. " + restore_hint(user, RIGHTS["delete"], DELETE_RIGHT_NAME)
        return jsonify(ok=False, error=message, errors={"deptcode": message}), 409
    return jsonify(ok=True, department=values), 201


@hr_bp.patch("/api/departments/<deptcode>")
@right_required(RIGHTS["edit"])
def api_edit_department(deptcode):
    if not DEPTCODE_RE.fullmatch(deptcode):
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, error="Invalid request."), 400
    values, errors = clean_department(data, creating=False)
    if errors:
        return jsonify(ok=False, error=FIX_FIELDS, errors=errors), 400

    code = deptcode.upper()
    try:
        result = update_department(code, values["deptname"], audit_name(current_user()))
    except psycopg2.Error:
        current_app.logger.exception("Editing a department failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500
    if result == NOT_FOUND:
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    return jsonify(ok=True, department={"deptcode": code, **values})


def change_deleted(deptcode, deleted):
    """Shared by Delete and Restore. The decorators on each route check who may do it."""
    if not DEPTCODE_RE.fullmatch(deptcode):
        return jsonify(ok=False, error=NOT_FOUND_MESSAGE), 404
    code = deptcode.upper()
    try:
        outcome = set_department_deleted(code, deleted, audit_name(current_user()))
    except psycopg2.Error:
        current_app.logger.exception("Deleting a department failed" if deleted else "Restoring a department failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500
    return change_response(
        outcome, "Department", code,
        f"Department {code} cannot be deleted while job history uses it.",
    )


@hr_bp.delete("/api/departments/<deptcode>")
@right_required(RIGHTS["delete"])
def api_delete_department(deptcode):
    return change_deleted(deptcode, True)


@hr_bp.post("/api/departments/<deptcode>/restore")
@roles_required(*SEE_DELETED_ROLES)
@right_required(RIGHTS["delete"])
def api_restore_department(deptcode):
    return change_deleted(deptcode, False)



# ---- Jobs (S3-DEV-02): the same as departments, on the job table ----------------------

JOB_NOT_FOUND = "Job not found."


@hr_bp.get("/hr/jobs")
@login_required
@checks_module_inside("hr")
def job_list():
    user = current_user()
    modules = module_access(user)
    module = next((m for m in modules if m["module_code"] == "hr"), None)
    if module is None or not module["accessible"]:
        abort(403)
    granted = {r["perm_code"] for r in module["rights"] if r["granted"]}
    status, default_status, see_deleted = list_status(user["role_code"], request.args.get("status"))

    q = request.args.get("q", "").strip()[:jobs.MAX_SEARCH]
    sort = request.args.get("sort", jobs.DEFAULT_SORT)
    if sort not in jobs.SORT_COLUMNS:
        sort = jobs.DEFAULT_SORT
    descending = request.args.get("dir") == "desc"
    page = request.args.get("page", 1, type=int)

    data = jobs.job_page(q, sort, descending, page, status=status, with_status=see_deleted)

    def link(**changes):
        args = {
            "q": q or None,
            "status": data["status"] if data["status"] != default_status else None,
            "sort": sort if sort != jobs.DEFAULT_SORT else None,
            "dir": "desc" if descending else None,
            "page": None,
        }
        args.update(changes)
        return url_for("hr.job_list", **args)

    def page_link(number):
        return link(page=number if number > 1 else None)

    def sort_link(key):
        return link(sort=key if key != jobs.DEFAULT_SORT else None, dir="desc" if sort == key and not descending else None, page=None)

    def status_link(key):
        return link(status=key if key != default_status else None, page=None)

    return render_template(
        "jobs.html",
        nav=build_nav(user, modules),
        hr_screens=HR_SCREENS,
        data=data,
        q=q,
        sort=sort,
        descending=descending,
        default_status=default_status,
        page_link=page_link,
        sort_link=sort_link,
        status_link=status_link,
        clear_link=link(q=None, page=None),
        see_deleted=see_deleted,
        # The buttons follow the rights (RIGHTS in app/jobs.py), and the routes below
        # check the same rights again on every save.
        **action_flags(granted, jobs.RIGHTS, see_deleted),
        limits={"jobcode": jobs.MAX_JOBCODE, "jobdesc": jobs.MAX_JOBDESC},
    )


@hr_bp.get("/api/jobs/<jobcode>")
@module_required("hr")
def api_get_job(jobcode):
    if not jobs.JOBCODE_RE.fullmatch(jobcode):
        return jsonify(ok=False, error=JOB_NOT_FOUND), 404
    try:
        job = jobs.get_job(jobcode.upper())
    except psycopg2.Error:
        current_app.logger.exception("Loading a job failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500
    if job is None:
        return jsonify(ok=False, error=JOB_NOT_FOUND), 404
    return jsonify(ok=True, job=job)


@hr_bp.post("/api/jobs")
@right_required(jobs.RIGHTS["add"])
def api_add_job():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, error="Invalid request."), 400
    values, errors = jobs.clean_job(data, creating=True)
    if errors:
        return jsonify(ok=False, error=FIX_FIELDS, errors=errors), 400

    user = current_user()
    try:
        result = jobs.create_job(values["jobcode"], values["jobdesc"], audit_name(user))
    except psycopg2.Error:
        current_app.logger.exception("Adding a job failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500

    if result == jobs.DUPLICATE:
        message = f"Job code {values['jobcode']} already exists."
        return jsonify(ok=False, error=message, errors={"jobcode": message}), 409
    if result == jobs.DELETED_DUPLICATE:
        message = f"Job code {values['jobcode']} belongs to a deleted job. " + restore_hint(user, jobs.RIGHTS["delete"], jobs.DELETE_RIGHT_NAME)
        return jsonify(ok=False, error=message, errors={"jobcode": message}), 409
    return jsonify(ok=True, job=values), 201


@hr_bp.patch("/api/jobs/<jobcode>")
@right_required(jobs.RIGHTS["edit"])
def api_edit_job(jobcode):
    if not jobs.JOBCODE_RE.fullmatch(jobcode):
        return jsonify(ok=False, error=JOB_NOT_FOUND), 404
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, error="Invalid request."), 400
    values, errors = jobs.clean_job(data, creating=False)
    if errors:
        return jsonify(ok=False, error=FIX_FIELDS, errors=errors), 400

    code = jobcode.upper()
    try:
        result = jobs.update_job(code, values["jobdesc"], audit_name(current_user()))
    except psycopg2.Error:
        current_app.logger.exception("Editing a job failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500
    if result == jobs.NOT_FOUND:
        return jsonify(ok=False, error=JOB_NOT_FOUND), 404
    return jsonify(ok=True, job={"jobcode": code, **values})


def change_job_deleted(jobcode, deleted):
    """Shared by Delete and Restore. The decorators on each route check who may do it."""
    if not jobs.JOBCODE_RE.fullmatch(jobcode):
        return jsonify(ok=False, error=JOB_NOT_FOUND), 404
    code = jobcode.upper()
    try:
        outcome = jobs.set_job_deleted(code, deleted, audit_name(current_user()))
    except psycopg2.Error:
        current_app.logger.exception("Deleting a job failed" if deleted else "Restoring a job failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500
    return change_response(outcome, "Job", code, f"Job {code} cannot be deleted while job history uses it.")


@hr_bp.delete("/api/jobs/<jobcode>")
@right_required(jobs.RIGHTS["delete"])
def api_delete_job(jobcode):
    return change_job_deleted(jobcode, True)


@hr_bp.post("/api/jobs/<jobcode>/restore")
@roles_required(*SEE_DELETED_ROLES)
@right_required(jobs.RIGHTS["delete"])
def api_restore_job(jobcode):
    return change_job_deleted(jobcode, False)



# ---- Employees: the list with search and filters (S3-DEV-03), Add and Edit (S3-DEV-04),
# Delete, Restore and the separation date (S3-DEV-05). Salary comes with S3-DEV-08.

EMPLOYEE_NOT_FOUND = "Employee not found."

@hr_bp.get("/hr/employees")
@login_required
@checks_module_inside("hr")
def employee_list():
    user = current_user()
    modules = module_access(user)
    module = next((m for m in modules if m["module_code"] == "hr"), None)
    if module is None or not module["accessible"]:
        abort(403)
    granted = {r["perm_code"] for r in module["rights"] if r["granted"]}
    status, default_status, see_deleted = list_status(user["role_code"], request.args.get("status"))

    q = request.args.get("q", "").strip()[:employees.MAX_SEARCH]
    sort = request.args.get("sort", employees.DEFAULT_SORT)
    if sort not in employees.SORT_COLUMNS:
        sort = employees.DEFAULT_SORT
    descending = request.args.get("dir") == "desc"
    page = request.args.get("page", 1, type=int)

    # Filters: only values the lists offer are used; anything else is ignored
    try:
        departments, jobs_offered = employees.filter_choices()
    except psycopg2.Error:
        current_app.logger.exception("Loading the employee filters failed")
        abort(500)
    dept = request.args.get("dept", "").strip().upper()
    if dept not in {d["code"] for d in departments}:
        dept = ""
    job = request.args.get("job", "").strip()
    if job != employees.NO_JOB:
        job = job.upper()
        if job not in {j["code"] for j in jobs_offered}:
            job = ""
    employment = request.args.get("employment", "")
    if employment not in employees.EMPLOYMENT:
        employment = ""

    data = employees.employee_page(q, dept, job, employment, sort, descending, page, status=status, with_status=see_deleted)
    flags = action_flags(granted, employees.RIGHTS, see_deleted)

    def link(**changes):
        args = {
            "q": q or None,
            "dept": dept or None,
            "job": job or None,
            "employment": employment or None,
            "status": data["status"] if data["status"] != default_status else None,
            "sort": sort if sort != employees.DEFAULT_SORT else None,
            "dir": "desc" if descending else None,
            "page": None,
        }
        args.update(changes)
        return url_for("hr.employee_list", **args)

    def page_link(number):
        return link(page=number if number > 1 else None)

    def sort_link(key):
        return link(sort=key if key != employees.DEFAULT_SORT else None, dir="desc" if sort == key and not descending else None, page=None)

    def status_link(key):
        return link(status=key if key != default_status else None, page=None)

    return render_template(
        "employees.html",
        nav=build_nav(user, modules),
        hr_screens=HR_SCREENS,
        data=data,
        q=q,
        dept=dept,
        job=job,
        employment=employment,
        filtered=bool(q or dept or job or employment),
        departments=departments,
        jobs=jobs_offered,
        no_job=employees.NO_JOB,
        employment_labels=employees.EMPLOYMENT_LABELS,
        sort=sort,
        descending=descending,
        default_status=default_status,
        page_link=page_link,
        sort_link=sort_link,
        status_link=status_link,
        clear_link=link(q=None, dept=None, job=None, employment=None, page=None),
        see_deleted=see_deleted,
        # The buttons follow the rights (RIGHTS in app/employees.py), and the routes below
        # check the same rights again on every save.
        **flags,
        limits=form_limits(flags),
    )


def form_limits(flags):
    """What the Add and Edit boxes allow, so the browser can catch mistakes before the server does."""
    if not (flags["can_add"] or flags["can_edit"]):
        return None
    day = today()
    return {
        "empno": employees.MAX_EMPNO,
        "lastname": employees.MAX_LASTNAME,
        "firstname": employees.MAX_FIRSTNAME,
        "min_date": employees.MIN_DATE.isoformat(),
        "birth_max": day.isoformat(),
        "hire_max": (day + datetime.timedelta(days=employees.HIRE_DAYS_AHEAD)).isoformat(),
        "sep_max": (day + datetime.timedelta(days=employees.LEAVE_DAYS_AHEAD)).isoformat(),
        "genders": employees.GENDERS,
    }


@hr_bp.get("/api/employees/<empno>")
@module_required("hr")
def api_get_employee(empno):
    if not employees.EMPNO_RE.fullmatch(empno):
        return jsonify(ok=False, error=EMPLOYEE_NOT_FOUND), 404
    try:
        employee = employees.get_employee(empno.upper())
    except psycopg2.Error:
        current_app.logger.exception("Loading an employee failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500
    if employee is None:
        return jsonify(ok=False, error=EMPLOYEE_NOT_FOUND), 404
    return jsonify(ok=True, employee=employee)


@hr_bp.post("/api/employees")
@right_required(employees.RIGHTS["add"])
def api_add_employee():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, error="Invalid request."), 400
    try:
        values, errors = employees.clean_employee(data, creating=True, today=today())
        if errors:
            return jsonify(ok=False, error=FIX_FIELDS, errors=errors), 400
        result = employees.create_employee(values, audit_name(current_user()))
    except psycopg2.Error:
        current_app.logger.exception("Adding an employee failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500

    if result == employees.DUPLICATE:
        message = f"Employee number {values['empno']} already exists."
        return jsonify(ok=False, error=message, errors={"empno": message}), 409
    if result == employees.DELETED_DUPLICATE:
        message = (f"Employee number {values['empno']} belongs to a deleted employee. "
                   + restore_hint(current_user(), employees.RIGHTS["delete"], employees.DELETE_RIGHT_NAME))
        return jsonify(ok=False, error=message, errors={"empno": message}), 409
    return jsonify(ok=True, employee=employees.employee_json(values["empno"], values)), 201


@hr_bp.patch("/api/employees/<empno>")
@right_required(employees.RIGHTS["edit"])
def api_edit_employee(empno):
    if not employees.EMPNO_RE.fullmatch(empno):
        return jsonify(ok=False, error=EMPLOYEE_NOT_FOUND), 404
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, error="Invalid request."), 400

    code = empno.upper()
    try:
        values, errors = employees.clean_employee(data, creating=False, today=today())
        if errors:
            return jsonify(ok=False, error=FIX_FIELDS, errors=errors), 400
        result, detail = employees.update_employee(code, values, audit_name(current_user()))
    except psycopg2.Error:
        current_app.logger.exception("Editing an employee failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500

    if result == employees.NOT_FOUND:
        return jsonify(ok=False, error=EMPLOYEE_NOT_FOUND), 404
    if result == employees.HIRED_AFTER_LEAVING:
        message = f"This employee left on {detail}, so the hire date must be on or before that date."
        return jsonify(ok=False, error=message, errors={"hiredate": message}), 400
    if result == employees.HIRED_AFTER_FIRST_JOB:
        message = f"Their job history starts on {detail}, so the hire date must be on or before that date."
        return jsonify(ok=False, error=message, errors={"hiredate": message}), 400
    if result == employees.LEFT_BEFORE_JOB_CHANGE:
        message = f"Their job history has a change on {detail}, so the separation date must be on or after that date."
        return jsonify(ok=False, error=message, errors={"sepdate": message}), 400
    if result == employees.LEFT_BEFORE_SALE:
        day, transno = detail
        message = f"They made sale {transno} on {day}, so the separation date must be on or after that date."
        return jsonify(ok=False, error=message, errors={"sepdate": message}), 400
    return jsonify(ok=True, employee=employees.employee_json(code, values, detail))


def change_employee_deleted(empno, deleted):
    """Shared by Delete and Restore. The decorators on each route check who may do it."""
    if not employees.EMPNO_RE.fullmatch(empno):
        return jsonify(ok=False, error=EMPLOYEE_NOT_FOUND), 404
    code = empno.upper()
    try:
        outcome = employees.set_employee_deleted(code, deleted, audit_name(current_user()))
    except psycopg2.Error:
        current_app.logger.exception("Deleting an employee failed" if deleted else "Restoring an employee failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500
    # The confirm dialog already says that someone who left gets a separation date instead
    return change_response(
        outcome, "Employee", code,
        f"Employee {code} cannot be deleted while job history, sales or a user account point to them.",
    )


@hr_bp.delete("/api/employees/<empno>")
@right_required(employees.RIGHTS["delete"])
def api_delete_employee(empno):
    return change_employee_deleted(empno, True)


@hr_bp.post("/api/employees/<empno>/restore")
@roles_required(*SEE_DELETED_ROLES)
@right_required(employees.RIGHTS["delete"])
def api_restore_employee(empno):
    return change_employee_deleted(empno, False)
