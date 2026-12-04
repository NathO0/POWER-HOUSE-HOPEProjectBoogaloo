-- S3-DBA-04: child-record delete checks for employee, department and job.
--
-- The rule already exists (S1-DBA-02, improved in S2-DBA-04): a parent row cannot be soft-deleted while it still
-- has active child rows. Checking every table that points to these three showed one missing:
--   employee:   refused while it has active job history, active sales, or (new) an active linked account
--               (app_user.empno, S3-DBA-03)
--   department: refused while active job history rows use it
--   job:        refused while active job history rows use it
-- The error is the same one the customer and product checks use: code 23503, constraint 'has_active_children',
-- and DETAIL now says what is blocking, with a count for each kind of child.
-- The customer, product and sales branches below are unchanged from S2-DBA-04.
-- Needs S3-DBA-03 applied (it adds app_user.empno).

CREATE OR REPLACE FUNCTION trg_check_children() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
DECLARE
    v_n      INT  := 0;
    v_a      INT  := 0;
    v_b      INT  := 0;
    v_c      INT  := 0;
    v_detail TEXT := '';
BEGIN
    IF NOT (NEW.is_deleted AND NOT OLD.is_deleted) THEN
        RETURN NEW;                                  -- not a soft delete
    END IF;

    CASE TG_TABLE_NAME
        WHEN 'employee' THEN
            SELECT count(*) INTO v_a FROM jobhistory WHERE empno = OLD.empno AND NOT is_deleted;
            SELECT count(*) INTO v_b FROM sales      WHERE empno = OLD.empno AND NOT is_deleted;
            SELECT count(*) INTO v_c FROM app_user   WHERE empno = OLD.empno AND NOT is_deleted;
            v_n := v_a + v_b + v_c;
            v_detail := format('%s active job history row(s), %s active sale(s) and %s active account(s) still exist for this employee.', v_a, v_b, v_c);
        WHEN 'department' THEN
            SELECT count(*) INTO v_n FROM jobhistory
             WHERE deptcode = OLD.deptcode AND NOT is_deleted;
            v_detail := format('%s active job history row(s) still use this department.', v_n);
        WHEN 'job' THEN
            SELECT count(*) INTO v_n FROM jobhistory
             WHERE jobcode = OLD.jobcode AND NOT is_deleted;
            v_detail := format('%s active job history row(s) still use this job.', v_n);
        WHEN 'customer' THEN
            SELECT count(*) INTO v_n FROM sales
             WHERE custno = OLD.custno AND NOT is_deleted;
            v_detail := format('%s active sale(s) still exist for this customer.', v_n);
        WHEN 'sales' THEN
            SELECT count(*) INTO v_n FROM (
                SELECT 1 FROM salesdetail WHERE transno = OLD.transno AND NOT is_deleted
                UNION ALL
                SELECT 1 FROM payment     WHERE transno = OLD.transno AND NOT is_deleted) c;
        WHEN 'product' THEN
            SELECT count(*) INTO v_a FROM salesdetail
             WHERE prodcode = OLD.prodcode AND NOT is_deleted;
            SELECT count(*) INTO v_b FROM pricehist
             WHERE prodcode = OLD.prodcode AND NOT is_deleted;
            v_n := v_a + v_b;
            v_detail := format('%s active sale line(s) and %s active price(s) still exist for this product.', v_a, v_b);
        ELSE
            NULL;                                    -- child tables: nothing to check
    END CASE;

    IF v_n > 0 THEN
        RAISE EXCEPTION 'Cannot delete % row: % active related record(s) still exist.', TG_TABLE_NAME, v_n
            USING ERRCODE   = 'foreign_key_violation',
                  CONSTRAINT = 'has_active_children',
                  TABLE      = TG_TABLE_NAME::text,
                  DETAIL     = v_detail;
    END IF;
    RETURN NEW;
END;
$$;

-- Indexes for the lookups above. (jobhistory by employee is already covered by its primary key, and
-- app_user by employee by the unique index from S3-DBA-03.)
CREATE INDEX jobhistory_deptcode_ix ON jobhistory (deptcode);
CREATE INDEX jobhistory_jobcode_ix  ON jobhistory (jobcode);
CREATE INDEX sales_empno_ix         ON sales (empno);
