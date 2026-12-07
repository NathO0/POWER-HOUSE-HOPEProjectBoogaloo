-- S2-DBA-05: demo data for customer, product and price history.
--
-- The 82 customers, 57 products and 79 price rows from the sample data (S1-DBA-02) stay as the base.
-- That data has no deleted rows, almost nothing that can be deleted, no product without a price,
-- no future-dated price, no product with 3 or more prices, no deleted price, and only 2 of the 5 units.
-- This file adds the small set of rows needed to show and test those cases. Codes start with D (customers)
-- and DM (products) so they are easy to tell apart from the sample data.
--
-- All names are fictional. No sales are added: the "delete is blocked" cases already exist in the sample data.
-- Rows can never be hard-deleted, so keep this set small. Needs S2-DBA-03 and S2-DBA-04 applied first.
-- Safe to run again: existing rows are left alone.
-- Price dates are fixed. DM0001 has a price dated 2027-01-01; after that date its current price changes.

-- Label the rows like the sample data ("ADD system ...")
SELECT set_config('app.username', 'system', true);

-- Customers (D0004 is deleted below, for the Restore demo)
INSERT INTO customer (custno, custname, address, payterm) VALUES
    ('D0001', 'Acme Corporation', '123 Main St, Metro City', '30D'),
    ('D0002', 'Globex Industries', '456 Oak Ave, Harbor Town', '45D'),
    ('D0003', 'Initech LLC', '789 Pine Rd, Silicon Valley', 'COD'),
    ('D0004', 'Umbrella Corp', '1 Raccoon City Blvd', 'COD'),
    ('D0005', 'Stark Enterprises', '200 Park Avenue, New York', '30D'),
    ('D0006', '100% Fresh Foods', '12 Market St, Quezon City', '30D'),
    ('D0007', 'A_B Trading Co', '34 Rizal Ave, Manila', '45D'),
    ('D0008', 'Maximum Length Corp.', '1234 Boundary Test Boulevard, Suite 50, Metro City', 'COD')
ON CONFLICT (custno) DO NOTHING;

-- Products (DM0004 is deleted below; DM0004 and DM0006 have no price on purpose)
INSERT INTO product (prodcode, description, unit) VALUES
    ('DM0001', 'Industrial Widget A', 'pc'),
    ('DM0002', 'Steel Bracket Heavy', 'pc'),
    ('DM0003', 'Lubricant Oil 5L', 'ltr'),
    ('DM0004', 'Safety Gloves XL', 'pkg'),
    ('DM0005', 'Copper Wire 2.5mm', 'mtr'),
    ('DM0006', 'Packing Tape Roll', 'ea'),
    ('DM0007', 'Price Test Item', 'pc'),
    ('DM0008', 'Heavy Duty Hydraulic Pump 5000', 'pkg')
ON CONFLICT (prodcode) DO NOTHING;

-- Price history
INSERT INTO pricehist (effdate, prodcode, unitprice) VALUES
    ('2026-01-01', 'DM0001', 12.50),
    ('2026-06-01', 'DM0001', 13.75),
    ('2027-01-01', 'DM0001', 14.50),
    ('2026-02-01', 'DM0002', 48.50),
    ('2026-02-01', 'DM0003', 28.00),
    ('2026-10-05', 'DM0005', 2.35),
    ('2026-01-01', 'DM0007', 10.00),
    ('2026-04-01', 'DM0007', 11.00),
    ('2026-07-01', 'DM0007', 12.00),
    ('2026-11-01', 'DM0007', 99.00),
    ('2026-03-01', 'DM0008', 1250.00)
ON CONFLICT (effdate, prodcode) DO NOTHING;

-- Soft-deleted demo rows (the delete rules from S2-DBA-04 allow these: none has active children)
UPDATE customer  SET is_deleted = TRUE WHERE custno   = 'D0004';
UPDATE product   SET is_deleted = TRUE WHERE prodcode = 'DM0004';
UPDATE pricehist SET is_deleted = TRUE WHERE prodcode = 'DM0007' AND effdate = '2026-11-01';   -- a price entered by mistake
