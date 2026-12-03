-- S2-DBA-04: child-record delete checks for customer and product.
--
-- The rule already exists (S1-DBA-02, trg_check_children): a parent row cannot be soft-deleted while it
-- still has active child rows.
--   customer: refused while it has active sales
--   product:  refused while it has active sale lines OR active price rows
-- Checking it showed two weak spots, fixed here without changing the rule itself:
--   1. The refusal was a plain error (code P0001, the same code as every other custom error), so the app
--      could only recognise it by reading the message text. It now uses error code 23503 and the constraint
--      name 'has_active_children', so the app can recognise it reliably. The message text is unchanged, and
--      DETAIL now says what is blocking (for a product: how many sale lines and how many prices).
--   2. The lookups on sales.custno and salesdetail.prodcode had no index (pricehist is covered by S2-DBA-01).
--
-- The other tables (employee, department, job, sales) get the same error code and constraint name, with
-- their existing rules unchanged.

CREATE OR REPLACE FUNCTION trg_check_children() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
DECLARE
    v_n      INT  := 0;
    v_a      INT  := 0;
    v_b      INT  := 0;
    v_detail TEXT := '';
BEGIN
    IF NOT (NEW.is_deleted AND NOT OLD.is_deleted) THEN
        RETURN NEW;                                  -- not a soft delete
    END IF;

    CASE TG_TABLE_NAME
        WHEN 'employee' THEN
            SELECT count(*) INTO v_n FROM (
                SELECT 1 FROM jobhistory WHERE empno = OLD.empno AND NOT is_deleted
                UNION ALL
                SELECT 1 FROM sales      WHERE empno = OLD.empno AND NOT is_deleted) c;
        WHEN 'department' THEN
            SELECT count(*) INTO v_n FROM jobhistory
             WHERE deptcode = OLD.deptcode AND NOT is_deleted;
        WHEN 'job' THEN
            SELECT count(*) INTO v_n FROM jobhistory
             WHERE jobcode = OLD.jobcode AND NOT is_deleted;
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

-- Indexes for the lookups above (the pricehist one comes from S2-DBA-01)
CREATE INDEX sales_custno_ix        ON sales (custno);
CREATE INDEX salesdetail_prodcode_ix ON salesdetail (prodcode);
