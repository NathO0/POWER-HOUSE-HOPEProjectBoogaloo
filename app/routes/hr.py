"""Human Resources screens (Sprint 3): departments (S3-DEV-01), jobs (S3-DEV-02), the
employee list (S3-DEV-03), the employee form (S3-DEV-04), employee delete, restore and
separation date (S3-DEV-05), job history (S3-DEV-06) and the employee profile (S3-DEV-07).
Salaries are shown only with View Job History (S3-DEV-08): see SALARY_RIGHT in app/permissions.py."""
import datetime

import psycopg2
from flask import Blueprint, abort, current_app, jsonify, render_template, request, url_for

from app.audit import audit_name
from app import employees, jobhistory, jobs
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
from app.permissions import (
    SALARY_RIGHT,
    action_flags,
    can_view_salary,
    checks_module_inside,
    module_required,
    right_required,
    roles_required,
    shows_salary,
    shows_salary_when_allowed,
)
from app.records import change_response, restore_hint
from app.security import current_user, login_required


hr_bp = Blueprint("hr", __name__)

# The HR sub-menu: (endpoint, label). Add each HR screen here when it is built.
# Employees come first: the HR tile opens that list (MODULE_SCREENS in app/navigation.py).
HR_SCREENS = [
    ("hr.employee_list", "Employees", None),
    ("hr.department_list", "Departments", None),
    ("hr.job_list", "Jobs", None),
    # Job history holds salaries, so it is listed only for View Job History (S3-DEV-06)
    ("hr.job_history_list", "Job history", SALARY_RIGHT),
]


def screens_for(granted):
    """The sub-menu entries this person may open: (endpoint, label). A third value in
    HR_SCREENS is a right the screen needs on top of any HR right."""
    return [(endpoint, label) for endpoint, label, right in HR_SCREENS if right is None or right in granted]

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
        hr_screens=screens_for(granted),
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
        hr_screens=screens_for(granted),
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
        hr_screens=screens_for(granted),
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
        can_view_history=can_view_salary(granted),
    )


@hr_bp.get("/hr/employees/<empno>")
@shows_salary_when_allowed
@login_required
@checks_module_inside("hr")
def employee_view(empno):
    """One employee's profile (S3-DEV-07): who they are, their job today and, for View Job
    History only, the job timeline with salaries. Users cannot open a deleted employee."""
    user = current_user()
    modules = module_access(user)
    module = next((m for m in modules if m["module_code"] == "hr"), None)
    if module is None or not module["accessible"]:
        abort(403)
    granted = {r["perm_code"] for r in module["rights"] if r["granted"]}
    see_deleted = user["role_code"] in SEE_DELETED_ROLES

    code = empno.upper()
    if not employees.EMPNO_RE.fullmatch(code):
        abort(404)
    day = today()
    person = employees.employee_profile(code, with_deleted=see_deleted, today=day)
    if person is None:
        abort(404)

    flags = action_flags(granted, employees.RIGHTS, see_deleted)
    can_view_history = can_view_salary(granted)
    # Salaries are read only for View Job History (the DBA's salary rule, S3-TST-04)
    timeline = jobhistory.job_timeline(code, day, person["sepdate"]) if can_view_history else None
    return render_template(
        "employee.html",
        nav=build_nav(user, modules),
        hr_screens=screens_for(granted),
        hr_current="hr.employee_list",
        person=person,
        timeline=timeline,
        can_view_history=can_view_history,
        can_add_history=can_view_history and jobhistory.RIGHTS["add"] in granted and not person["is_deleted"],
        salary_text=jobhistory.salary_text,
        see_deleted=see_deleted,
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



# ---- Job history (S3-DEV-06): promotions and transfers, with effective date and salary ----
# The screen and every answer holding a salary need View Job History (hr.jhView).

JH_NOT_FOUND = "Job record not found."
SAME_DATE = "This employee already has a job record starting on that date."


@hr_bp.get("/hr/job-history")
@shows_salary
@right_required(SALARY_RIGHT)
def job_history_list():
    user = current_user()
    modules = module_access(user)
    module = next((m for m in modules if m["module_code"] == "hr"), None)
    granted = {r["perm_code"] for r in module["rights"] if r["granted"]} if module else set()
    status, default_status, see_deleted = list_status(user["role_code"], request.args.get("status"))

    # ?employee=NUMBER shows one employee's history, newest first. Users cannot open a deleted employee's.
    employee = None
    code = request.args.get("employee", "").strip().upper()
    if code:
        if not employees.EMPNO_RE.fullmatch(code):
            abort(404)
        employee = jobhistory.employee_summary(code, with_deleted=see_deleted)
        if employee is None:
            abort(404)

    q = "" if employee else request.args.get("q", "").strip()[:jobhistory.MAX_SEARCH]
    default_sort = "effdate" if employee else jobhistory.DEFAULT_SORT
    sort = request.args.get("sort", default_sort)
    if sort not in jobhistory.SORT_COLUMNS:
        sort = default_sort
    # Dates read newest first unless asked otherwise; everything else A to Z
    default_desc = sort == "effdate"
    descending = {"desc": True, "asc": False}.get(request.args.get("dir"), default_desc)
    page = request.args.get("page", 1, type=int)

    data = jobhistory.job_history_page(q, employee["empno"] if employee else None, sort, descending, page,
                                       status=status, with_status=see_deleted)

    def link(**changes):
        args = {
            "employee": employee["empno"] if employee else None,
            "q": q or None,
            "status": data["status"] if data["status"] != default_status else None,
            "sort": sort if sort != default_sort else None,
            "dir": None if descending == default_desc else ("desc" if descending else "asc"),
            "page": None,
        }
        args.update(changes)
        return url_for("hr.job_history_list", **args)

    def page_link(number):
        return link(page=number if number > 1 else None)

    def sort_link(key):
        key_default_desc = key == "effdate"
        flip = sort == key
        want_desc = (not descending) if flip else key_default_desc
        return link(sort=key if key != default_sort else None,
                    dir=None if want_desc == key_default_desc else ("desc" if want_desc else "asc"), page=None)

    def status_link(key):
        return link(status=key if key != default_status else None, page=None)

    # The buttons follow the rights (RIGHTS in app/jobhistory.py), and the routes below
    # check the same rights again. A deleted employee's history is read-only.
    active_employee = employee is None or not employee["is_deleted"]
    flags = {name: allowed and active_employee for name, allowed in action_flags(granted, jobhistory.RIGHTS, see_deleted).items()}
    choices = None
    if flags["can_add"] or flags["can_edit"]:
        people, jobs_offered, depts = jobhistory.form_choices()
        day = today()
        choices = {
            "people": people if employee is None else [],
            "jobs": jobs_offered,
            "depts": depts,
            "today": day.isoformat(),
            "date_max": (day + datetime.timedelta(days=jobhistory.CHANGE_DAYS_AHEAD)).isoformat(),
        }
    return render_template(
        "job_history.html",
        nav=build_nav(user, modules),
        hr_screens=screens_for(granted),
        data=data,
        employee=employee,
        q=q,
        sort=sort,
        descending=descending,
        default_status=default_status,
        page_link=page_link,
        sort_link=sort_link,
        status_link=status_link,
        clear_link=link(q=None, page=None),
        see_deleted=see_deleted,
        salary_text=jobhistory.salary_text,
        choices=choices,
        **flags,
    )


def job_history_problem(outcome, user):
    """The JSON answer for a refused add or edit: (body, status)."""
    result, detail = outcome["result"], outcome.get("detail")
    field_errors = {
        jobhistory.EMPLOYEE_NOT_FOUND: ("empno", "Employee not found."),
        jobhistory.JOB_UNAVAILABLE: ("jobcode", f"Job {detail} is not available. Choose an active job."),
        jobhistory.DEPT_UNAVAILABLE: ("deptcode", f"Department {detail} is not available. Choose an active department."),
        jobhistory.BEFORE_HIRE: ("effdate", f"They were hired on {detail}, so the job can start on or after that date."),
        jobhistory.AFTER_LEAVING: ("effdate", f"They left on {detail}, so a job change cannot start after that date."),
        jobhistory.DATE_TAKEN: ("effdate", SAME_DATE),
        jobhistory.DELETED_TWIN: ("effdate", "A deleted job record has this job and date. "
                                  + restore_hint(user, jobhistory.RIGHTS["delete"], jobhistory.DELETE_RIGHT_NAME)),
    }
    if result == jobhistory.EMPLOYEE_DELETED:
        return jsonify(ok=False, error="This employee is deleted. Restore the employee first."), 409
    if result == jobhistory.NOT_FOUND:
        return jsonify(ok=False, error=JH_NOT_FOUND), 404
    field, message = field_errors[result]
    return jsonify(ok=False, error=message, errors={field: message}), 409 if result in (jobhistory.DATE_TAKEN, jobhistory.DELETED_TWIN) else 400


@hr_bp.get("/api/job-history/<empno>/<jobcode>/<effdate>")
@shows_salary
@right_required(SALARY_RIGHT)
def api_get_job_history(empno, jobcode, effdate):
    key = jobhistory.key_from_url(empno, jobcode, effdate)
    if key is None:
        return jsonify(ok=False, error=JH_NOT_FOUND), 404
    try:
        record = jobhistory.get_job_history(*key)
    except psycopg2.Error:
        current_app.logger.exception("Loading a job record failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500
    if record is None:
        return jsonify(ok=False, error=JH_NOT_FOUND), 404
    return jsonify(ok=True, record=record)


@hr_bp.post("/api/job-history")
@right_required(jobhistory.RIGHTS["add"])
def api_add_job_history():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, error="Invalid request."), 400
    user = current_user()
    try:
        values, errors = jobhistory.clean_job_history(data, creating=True, today=today())
        if errors:
            return jsonify(ok=False, error=FIX_FIELDS, errors=errors), 400
        outcome = jobhistory.create_job_history(values, audit_name(user))
    except psycopg2.Error:
        current_app.logger.exception("Adding a job record failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500
    if outcome["result"] != jobhistory.OK:
        return job_history_problem(outcome, user)
    return jsonify(ok=True, record=jobhistory.as_json(values["empno"], values)), 201


@hr_bp.patch("/api/job-history/<empno>/<jobcode>/<effdate>")
@right_required(jobhistory.RIGHTS["edit"])
def api_edit_job_history(empno, jobcode, effdate):
    key = jobhistory.key_from_url(empno, jobcode, effdate)
    if key is None:
        return jsonify(ok=False, error=JH_NOT_FOUND), 404
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, error="Invalid request."), 400
    user = current_user()
    try:
        values, errors = jobhistory.clean_job_history(data, creating=False, today=today())
        if errors:
            return jsonify(ok=False, error=FIX_FIELDS, errors=errors), 400
        outcome = jobhistory.update_job_history(*key, values, audit_name(user))
    except psycopg2.Error:
        current_app.logger.exception("Editing a job record failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500
    if outcome["result"] != jobhistory.OK:
        return job_history_problem(outcome, user)
    return jsonify(ok=True, record=jobhistory.as_json(key[0], values))


def change_job_history_deleted(empno, jobcode, effdate, deleted):
    """Shared by Delete and Restore. The decorators on each route check who may do it.
    A refused restore says why in "detail", which also tells the dialog that trying
    again cannot work until something else changes."""
    key = jobhistory.key_from_url(empno, jobcode, effdate)
    if key is None:
        return jsonify(ok=False, error=JH_NOT_FOUND), 404
    try:
        outcome = jobhistory.set_job_history_deleted(*key, deleted, audit_name(current_user()))
    except psycopg2.Error:
        current_app.logger.exception("Deleting a job record failed" if deleted else "Restoring a job record failed")
        return jsonify(ok=False, error=SERVER_ERROR), 500
    result, detail = outcome["result"], outcome.get("detail")
    label = f"{key[0]} {key[1]} from {key[2]}"
    if result == jobhistory.OK:
        return jsonify(ok=True, key="/".join([key[0], key[1], key[2].isoformat()]), is_deleted=deleted)
    if result == jobhistory.NOT_FOUND:
        return jsonify(ok=False, error=JH_NOT_FOUND), 404
    if result == jobhistory.ALREADY_DELETED:
        return jsonify(ok=False, error=f"Job record {label} is already deleted."), 409
    if result == jobhistory.ALREADY_ACTIVE:
        return jsonify(ok=False, error=f"Job record {label} is already active."), 409
    reasons = {
        jobhistory.EMPLOYEE_DELETED: "The employee is deleted. Restore the employee first.",
        jobhistory.JOB_UNAVAILABLE: f"Job {detail} is deleted. Restore the job first.",
        jobhistory.DEPT_UNAVAILABLE: f"Department {detail} is deleted. Restore the department first.",
        jobhistory.BEFORE_HIRE: f"The employee is now hired from {detail}, after this record's date.",
        jobhistory.AFTER_LEAVING: f"The employee left on {detail}, before this record's date.",
        jobhistory.DATE_TAKEN: SAME_DATE,
    }
    return jsonify(ok=False, error=f"Job record {label} cannot be restored.", detail=reasons[result]), 409


@hr_bp.delete("/api/job-history/<empno>/<jobcode>/<effdate>")
@right_required(jobhistory.RIGHTS["delete"])
def api_delete_job_history(empno, jobcode, effdate):
    return change_job_history_deleted(empno, jobcode, effdate, True)


@hr_bp.post("/api/job-history/<empno>/<jobcode>/<effdate>/restore")
@roles_required(*SEE_DELETED_ROLES)
@right_required(jobhistory.RIGHTS["delete"])
def api_restore_job_history(empno, jobcode, effdate):
    return change_job_history_deleted(empno, jobcode, effdate, False)
