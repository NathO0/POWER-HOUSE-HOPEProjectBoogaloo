-- S4-DBA-05: Add descriptive DETAIL message to sales child-record delete check
-- Aligns WHEN 'sales' in trg_check_children() with customer, product, employee, department, and job
-- so 409 Conflict responses tell the user exactly how many active sale lines and payments block deletion.

CREATE OR REPLACE FUNCTION public.trg_check_children() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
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
            SELECT count(*) INTO v_a FROM salesdetail WHERE transno = OLD.transno AND NOT is_deleted;
            SELECT count(*) INTO v_b FROM payment     WHERE transno = OLD.transno AND NOT is_deleted;
            v_n := v_a + v_b;
            v_detail := format('%s active sale line(s) and %s active payment(s) still exist for this sale.', v_a, v_b);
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
            USING ERRCODE    = 'foreign_key_violation',
                  CONSTRAINT = 'has_active_children',
                  TABLE      = TG_TABLE_NAME::text,
                  DETAIL     = v_detail;
    END IF;
    RETURN NEW;
END;
$$;