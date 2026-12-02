-- S2-DBA-01: indexes for the customer and product list screens (search), plus the price-history lookup.
--
-- The customer_active and product_active views already exist (created in S1-DBA-02, rebuilt in S1-DBA-06),
-- so this migration does not change them. It only adds indexes.
--
-- Why trigram (pg_trgm) indexes: the list screens search "as you type" with ILIKE '%text%'. A normal index
-- cannot help when the text can appear anywhere in the value; a trigram index can.
-- Why every searched column has one: the search is an OR across columns, and PostgreSQL can only use
-- the indexes for an OR if every column in it has a usable index.

CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA extensions;

-- Customer search: number, name, address
CREATE INDEX customer_custno_trgm_ix   ON customer USING gin (custno   extensions.gin_trgm_ops);
CREATE INDEX customer_custname_trgm_ix ON customer USING gin (custname extensions.gin_trgm_ops);
CREATE INDEX customer_address_trgm_ix  ON customer USING gin (address  extensions.gin_trgm_ops);

-- Product search: code, description
CREATE INDEX product_prodcode_trgm_ix    ON product USING gin (prodcode    extensions.gin_trgm_ops);
CREATE INDEX product_description_trgm_ix ON product USING gin (description extensions.gin_trgm_ops);

-- Current price of a product: the primary key of pricehist starts with effdate, so looking up one product's
-- prices (newest first) needs its own index. S2-DBA-02 (price as of a date) relies on this.
CREATE INDEX pricehist_prodcode_effdate_ix ON pricehist (prodcode, effdate DESC);
