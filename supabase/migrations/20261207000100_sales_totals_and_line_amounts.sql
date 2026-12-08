-- Resolves historical unit price as of sales.salesdate via price_as_of(),
-- computes per-line amounts, and aggregates active line items per sale header.

-- 1. Line-level view: active salesdetail rows with resolved unitprice and line_amount
CREATE OR REPLACE VIEW public.salesdetail_amounts AS
SELECT
    sd.transno,
    sd.prodcode,
    p.description                                           AS product_description,
    p.unit,
    sd.quantity,
    public.price_as_of(sd.prodcode, s.salesdate)            AS unitprice,
    ROUND(
        COALESCE(sd.quantity, 0) * COALESCE(public.price_as_of(sd.prodcode, s.salesdate), 0),
        2
    )::numeric(12,2)                                        AS line_amount,
    sd.is_deleted,
    sd.stamp
FROM public.salesdetail sd
JOIN public.sales s
  ON s.transno = sd.transno
LEFT JOIN public.product p
  ON p.prodcode = sd.prodcode
WHERE NOT sd.is_deleted
  AND NOT s.is_deleted;

COMMENT ON VIEW public.salesdetail_amounts IS
    'Active sales line items with historical unit price (as of salesdate) and computed line_amount.';

-- 2. Header-level view: sales transactions with customer, salesperson, line count, and total_amount
CREATE OR REPLACE VIEW public.sales_totals AS
SELECT
    s.transno,
    s.salesdate,
    s.custno,
    c.custname,
    c.payterm,
    s.empno,
    TRIM(COALESCE(e.firstname, '') || ' ' || COALESCE(e.lastname, '')) AS salesperson_name,
    COUNT(sda.prodcode)::integer                            AS line_count,
    COALESCE(SUM(sda.quantity), 0)::numeric(12,2)           AS total_quantity,
    COALESCE(SUM(sda.line_amount), 0)::numeric(12,2)        AS total_amount,
    s.is_deleted,
    s.stamp
FROM public.sales s
LEFT JOIN public.customer c
  ON c.custno = s.custno
LEFT JOIN public.employee e
  ON e.empno = s.empno
LEFT JOIN public.salesdetail_amounts sda
  ON sda.transno = s.transno
WHERE NOT s.is_deleted
GROUP BY
    s.transno,
    s.salesdate,
    s.custno,
    c.custname,
    c.payterm,
    s.empno,
    e.firstname,
    e.lastname,
    s.is_deleted,
    s.stamp;

COMMENT ON VIEW public.sales_totals IS
    'Active sales headers joined with customer/salesperson info and aggregated line_count and total_amount.';

-- 3. Optional helper function for single-transaction total lookup
CREATE OR REPLACE FUNCTION public.sales_total_amount(p_transno character varying)
RETURNS numeric
LANGUAGE sql
STABLE
AS $$
    SELECT COALESCE(SUM(line_amount), 0)::numeric(12,2)
      FROM public.salesdetail_amounts
     WHERE transno = p_transno;
$$;

COMMENT ON FUNCTION public.sales_total_amount(character varying) IS
    'Returns the total active line amount for a given transaction number (0.00 if none).';

-- Lock down direct PostgREST public API access (matches 20261031000400_hope_lock_down_public_api.sql)
REVOKE ALL ON TABLE public.salesdetail_amounts FROM anon, authenticated;
REVOKE ALL ON TABLE public.sales_totals FROM anon, authenticated;
REVOKE ALL ON FUNCTION public.sales_total_amount(character varying) FROM PUBLIC, anon, authenticated;