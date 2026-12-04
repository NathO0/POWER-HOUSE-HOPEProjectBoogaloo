-- S2-DBA-02: current price as of a given date.
--
-- price_as_of(prodcode, date)
--   The unit price that applies to a product on a date: the newest price whose effective date is on or
--   before that date, ignoring soft-deleted price rows. Returns NULL when the product has no price yet on
--   that date (the product screens show this as a dash). Future-dated prices are ignored.
--   With no date given it uses today in the Philippines (Asia/Manila), because the database clock runs
--   on UTC and would otherwise show yesterday's price until 8:00 AM.
--   Use the sale date for sale lines:  price_as_of(d.prodcode, s.salesdate)
--
-- product_current_price
--   Active products with their price today (unitprice is NULL when there is none). For the User role's
--   product list. Admins read the product table directly and call price_as_of() themselves.
--
-- Uses the index pricehist_prodcode_effdate_ix from S2-DBA-01.

CREATE OR REPLACE FUNCTION price_as_of(
    p_prodcode VARCHAR,
    p_date     DATE DEFAULT (now() AT TIME ZONE 'Asia/Manila')::date
) RETURNS NUMERIC
LANGUAGE sql STABLE AS $$
    SELECT p.unitprice
      FROM pricehist p
     WHERE p.prodcode = p_prodcode
       AND p.effdate <= p_date
       AND NOT p.is_deleted
     ORDER BY p.effdate DESC
     LIMIT 1;
$$;

CREATE VIEW product_current_price AS
SELECT pr.prodcode,
       pr.description,
       pr.unit,
       price_as_of(pr.prodcode) AS unitprice
  FROM product pr
 WHERE NOT pr.is_deleted;

-- Keep Supabase's automatic public API away from the new objects (same approach as the other migrations).
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
        REVOKE ALL ON FUNCTION price_as_of(VARCHAR, DATE) FROM PUBLIC, anon, authenticated;
        REVOKE ALL ON TABLE product_current_price FROM anon, authenticated;
    END IF;
END;
$$;
