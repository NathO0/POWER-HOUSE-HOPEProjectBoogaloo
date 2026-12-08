-- S3-DBA-03: link app_user.empno to employee.
--
-- An account can be linked to the employee it belongs to.
--   * The link is OPTIONAL: accounts such as the team's superadmins have no employee record, and a newly
--     registered user has none until an Admin sets it.
--   * An employee can have only ONE active account. Deleting an account frees the employee for another one
--     (like the job history date rule). Restoring a deleted account onto an employee that is now linked elsewhere fails.
--   * The employee must exist. (A deleted employee can still be named: the Admin screen should offer active
--     employees only.)
-- Errors (code 23505 and 23503) name the rule, so the app can show a clear message:
--   app_user_empno_uq  another active account is already linked to that employee
--   app_user_empno_fk  no such employee
-- Deleting an employee that has an active linked account is handled in S3-DBA-04.

ALTER TABLE app_user ADD COLUMN empno VARCHAR(5);

ALTER TABLE app_user
    ADD CONSTRAINT app_user_empno_fk FOREIGN KEY (empno) REFERENCES employee (empno);

CREATE UNIQUE INDEX app_user_empno_uq ON app_user (empno) WHERE empno IS NOT NULL AND NOT is_deleted;

COMMENT ON COLUMN app_user.empno IS 'The employee this account belongs to. Optional. One active account per employee.';

-- Let the User Management screen see the link. The new column goes at the end, so the view keeps its
-- existing columns and its restricted access (password_hash stays out of it).
CREATE OR REPLACE VIEW app_user_active AS
    SELECT user_id, email, first_name, last_name, role_code, account_status, is_blocked, is_deleted, stamp, empno
      FROM app_user
     WHERE NOT is_deleted;
