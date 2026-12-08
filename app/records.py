"""Soft delete and restore for any table a screen can delete from (guide 3.3).

The customer and product screens use this, and the HR screens in Sprint 3 can too:
add the table and its key column to SOFT_DELETE_TABLES.
"""
from flask import jsonify
from psycopg2 import errors, sql

from app.db import get_connection
from app.listing import SEE_DELETED_ROLES
from app.permissions import has_right

# What set_record_deleted reports
OK = "ok"
NOT_FOUND = "not_found"
ALREADY_DELETED = "already_deleted"
ALREADY_ACTIVE = "already_active"
HAS_CHILDREN = "has_children"  # the database refused the delete: active child rows still point at it

# Tables whose rows a screen may soft-delete, with their one-column key. Only
# these fixed names are ever put into the SQL text.
SOFT_DELETE_TABLES = {
    "employee": "empno",
    "customer": "custno",
    "product": "prodcode",
    "department": "deptcode",
    "job": "jobcode",
}


def set_record_deleted(table, key, deleted, actor_name):
    """Soft-delete (deleted=True) or restore (deleted=False) one row of a table in SOFT_DELETE_TABLES.

    Returns {"result": OK}, {"result": NOT_FOUND}, {"result": ALREADY_DELETED} or
    {"result": ALREADY_ACTIVE} when there is nothing to change, or, for a delete,
    {"result": HAS_CHILDREN, "detail": ...} when the row still has active children.

    The database decides about the children (S2-DBA-04): its trigger refuses the
    delete with error code 23503 and the constraint name has_active_children, and
    its DETAIL says what is in the way, for example "3 active sale(s) still exist
    for this customer." Both are checked, because 23503 is also the code of an
    ordinary foreign key error. Restoring is never refused. The triggers on the
    table write the DELETE or RESTORE stamp and the audit_log entry, using the
    name given to app.username.
    """
    key_column = SOFT_DELETE_TABLES[table]
    lock = sql.SQL("SELECT is_deleted FROM {} WHERE {} = %s FOR UPDATE").format(
        sql.Identifier(table), sql.Identifier(key_column)
    )
    change = sql.SQL("UPDATE {} SET is_deleted = %s WHERE {} = %s").format(
        sql.Identifier(table), sql.Identifier(key_column)
    )
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.username', %s, true)", (actor_name,))
            # Lock the row, so two people clicking at once take turns
            cur.execute(lock, (key,))
            row = cur.fetchone()
            if row is None:
                return {"result": NOT_FOUND}
            if row[0] == deleted:
                return {"result": ALREADY_DELETED if deleted else ALREADY_ACTIVE}
            cur.execute(change, (deleted, key))
            return {"result": OK, "deleted": deleted}
    except errors.ForeignKeyViolation as error:
        # The block above has already rolled the transaction back
        if not deleted or error.diag.constraint_name != "has_active_children":
            raise
        return {"result": HAS_CHILDREN, "detail": error.diag.message_detail or ""}
    finally:
        conn.close()


def change_response(outcome, noun, key, blocked_message):
    """The JSON answer to a Delete or Restore, for the routes.

    noun is how the screen names the record ("Customer"), and blocked_message is
    what to say when the database refuses because of active child rows. Its reason
    goes in "detail". A refusal is 409 Conflict, not 500: nothing is broken.
    """
    result = outcome["result"]
    if result == NOT_FOUND:
        return jsonify(ok=False, error=f"{noun} not found."), 404
    if result == ALREADY_DELETED:
        return jsonify(ok=False, error=f"{noun} {key} is already deleted."), 409
    if result == ALREADY_ACTIVE:
        return jsonify(ok=False, error=f"{noun} {key} is already active."), 409
    if result == HAS_CHILDREN:
        return jsonify(ok=False, error=blocked_message, detail=outcome["detail"]), 409
    return jsonify(ok=True, key=key, is_deleted=outcome.get("deleted"))


def can_restore(user, perm_code):
    """Restoring undoes a delete, so it takes the record's Delete right. It also needs
    a role that can see deleted records (guide 3.3), because the Restore button lives
    on the Inactive and All tabs."""
    return user["role_code"] in SEE_DELETED_ROLES and has_right(perm_code)


def restore_hint(user, perm_code, perm_name):
    """What to tell someone who tries to reuse the key of a deleted record."""
    if can_restore(user, perm_code):
        return "Restore it from the Inactive tab."
    if user["role_code"] in SEE_DELETED_ROLES:
        return f"Restoring it needs the {perm_name} right."
    return "Ask an admin to restore it."
