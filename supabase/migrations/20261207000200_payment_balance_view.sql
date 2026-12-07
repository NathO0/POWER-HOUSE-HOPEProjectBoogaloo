-- S4-DBA-02: Payment balance views (per transaction and per customer)
-- Builds on public.sales_totals (S4-DBA-01) and public.payment (S1-DBA-02).

-- 1. Transaction-level balance view: total_amount vs. active payments per sale
CREATE OR REPLACE VIEW public.sales_balances AS
WITH active_payments AS (
    SELECT
        p.transno,
        COUNT(p.orno)::integer                      AS payment_count,
        COALESCE(SUM(p.amount), 0)::numeric(12,2)   AS amount_paid,
        MAX(p.paydate)                              AS last_paydate
    FROM public.payment p
    WHERE NOT p.is_deleted
    GROUP BY p.transno
)
SELECT
    st.transno,
    st.salesdate,
    st.custno,
    st.custname,
    st.payterm,
    st.empno,
    st.salesperson_name,
    st.line_count,
    st.total_amount,
    COALESCE(ap.payment_count, 0)                                       AS payment_count,
    COALESCE(ap.amount_paid, 0)::numeric(12,2)                          AS amount_paid,
    (st.total_amount - COALESCE(ap.amount_paid, 0))::numeric(12,2)      AS balance,
    ap.last_paydate,
    CASE
        WHEN st.total_amount = 0 AND COALESCE(ap.amount_paid, 0) = 0 THEN 'No Lines'
        WHEN (st.total_amount - COALESCE(ap.amount_paid, 0)) <= 0    THEN 'Paid'
        WHEN COALESCE(ap.amount_paid, 0) > 0                        THEN 'Partial'
        ELSE 'Unpaid'
    END                                                                 AS payment_status,
    st.is_deleted,
    st.stamp
FROM public.sales_totals st
LEFT JOIN active_payments ap
  ON ap.transno = st.transno;

COMMENT ON VIEW public.sales_balances IS
    'Active sales transactions with total_amount, active amount_paid, remaining balance, and payment_status.';

-- 2. Customer-level balance summary view: total sales, total paid, and open balance per active customer
CREATE OR REPLACE VIEW public.customer_balances AS
SELECT
    c.custno,
    c.custname,
    c.address,
    c.payterm,
    COUNT(sb.transno)::integer                          AS transaction_count,
    COALESCE(SUM(sb.total_amount), 0)::numeric(12,2)    AS total_sales,
    COALESCE(SUM(sb.amount_paid), 0)::numeric(12,2)     AS total_paid,
    COALESCE(SUM(sb.balance), 0)::numeric(12,2)         AS total_balance,
    COUNT(sb.transno) FILTER (WHERE sb.balance > 0)::integer AS unpaid_or_partial_count,
    c.is_deleted,
    c.stamp
FROM public.customer c
LEFT JOIN public.sales_balances sb
  ON sb.custno = c.custno
WHERE NOT c.is_deleted
GROUP BY
    c.custno,
    c.custname,
    c.address,
    c.payterm,
    c.is_deleted,
    c.stamp;

COMMENT ON VIEW public.customer_balances IS
    'Active customers with aggregated total_sales, total_paid, and remaining total_balance.';

-- 3. Helper index for fast payment aggregation by transno
CREATE INDEX IF NOT EXISTS payment_transno_ix
    ON public.payment USING btree (transno)
    WHERE (NOT is_deleted);

-- 4. Optional helper function for single-transaction remaining balance lookup
CREATE OR REPLACE FUNCTION public.sales_balance_amount(p_transno character varying)
RETURNS numeric
LANGUAGE sql
STABLE
AS $$
    SELECT COALESCE(balance, 0)::numeric(12,2)
      FROM public.sales_balances
     WHERE transno = p_transno;
$$;

COMMENT ON FUNCTION public.sales_balance_amount(character varying) IS
    'Returns the remaining active balance (total_amount - amount_paid) for a given transaction number.';

-- 5. Lock down direct PostgREST public API access (matches S1-DBA-02 & S4-DBA-01)
REVOKE ALL ON TABLE public.sales_balances FROM anon, authenticated;
REVOKE ALL ON TABLE public.customer_balances FROM anon, authenticated;
REVOKE ALL ON FUNCTION public.sales_balance_amount(character varying) FROM PUBLIC, anon, authenticated;
