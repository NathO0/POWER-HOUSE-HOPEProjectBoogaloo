-- S2-DBA-03: validation constraints (payterm, unit).
--
-- The value rules already exist from S1-DBA-02:
--   customer.payterm  must be one of  COD, 30D, 45D          (constraint pay_ck)
--   product.unit      must be one of  pc, ea, mtr, pkg, ltr  (constraint unit_ck)
-- but a CHECK lets NULL through, so a customer without payment terms or a product without a unit
-- was still accepted. This migration closes that gap: both columns become required.
--
-- If any existing row has no value, this file fails with a clear message and nothing is applied
-- (the sample data has none). Fix those rows first, then run it again.
--
-- Apply after the customer and product forms (S2-DEV-02, S2-DEV-05) always send a value.

ALTER TABLE customer ALTER COLUMN payterm SET NOT NULL;
ALTER TABLE product  ALTER COLUMN unit    SET NOT NULL;
