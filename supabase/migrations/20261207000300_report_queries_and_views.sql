-- S4-DBA-03: Report views, parameterized Top-N report functions, and date-range index
-- Covers all 7 reports in the Reports module (guide 3.7):
--   1. Product Master List      (rpt_product_master)
--   2. Active Employees         (rpt_active_employees)
--   3. All Employees            (rpt_all_employees)
--   4. Employee Job History     (rpt_employee_job_history)
--   5. Top Customers            (rpt_top_customers(start_date, end_date, top_n))
--   6. Top Products             (rpt_top_products(start_date, end_date, top_n))
--   7. Top Sales                (rpt_top_sales(start_date, end_date, top_n))

-- 0. Index to accelerate date-range filtering on active sales
CREATE INDEX IF NOT EXISTS sales_salesdate_ix
    ON public.sales USING btree (salesdate DESC)
    WHERE (NOT is_deleted);

-- 1. Report 1: Product Master List (reports.productMaster)
CREATE OR REPLACE VIEW public.rpt_product_master AS
SELECT
    p.prodcode,
    p.description,
    p.unit,
    public.price_as_of(p.prodcode) AS current_unitprice
FROM public.product p
WHERE NOT p.is_deleted
ORDER BY p.prodcode;

COMMENT ON VIEW public.rpt_product_master IS
    'Report 1 (reports.productMaster): Active products with current unit price as of today (Asia/Manila).';

-- 2. Report 2: Active Employees (reports.activeEmployees)
-- Excludes soft-deleted employees AND employees with a separation date (sepdate IS NOT NULL).
CREATE OR REPLACE VIEW public.rpt_active_employees AS
SELECT
    ecj.empno,
    ecj.lastname,
    ecj.firstname,
    TRIM(COALESCE(ecj.lastname, '') || ', ' || COALESCE(ecj.firstname, '')) AS full_name,
    ecj.gender,
    ecj.birthdate,
    ecj.hiredate,
    ecj.jobcode,
    ecj.jobdesc,
    ecj.deptcode,
    ecj.deptname,
    ecj.job_since
FROM public.employee_current_job ecj
WHERE ecj.sepdate IS NULL
ORDER BY ecj.lastname, ecj.firstname, ecj.empno;

COMMENT ON VIEW public.rpt_active_employees IS
    'Report 2 (reports.activeEmployees): Non-deleted, currently employed staff (sepdate IS NULL) with current job and department.';

-- 3. Report 3: All Employees (reports.allEmployees)
-- Includes both active and separated (non-deleted) employees with employment status.
CREATE OR REPLACE VIEW public.rpt_all_employees AS
SELECT
    ecj.empno,
    ecj.lastname,
    ecj.firstname,
    TRIM(COALESCE(ecj.lastname, '') || ', ' || COALESCE(ecj.firstname, '')) AS full_name,
    ecj.gender,
    ecj.birthdate,
    ecj.hiredate,
    ecj.sepdate,
    CASE
        WHEN ecj.sepdate IS NULL THEN 'Active'
        ELSE 'Separated'
    END AS employment_status,
    ecj.jobcode,
    ecj.jobdesc,
    ecj.deptcode,
    ecj.deptname,
    ecj.job_since
FROM public.employee_current_job ecj
ORDER BY ecj.lastname, ecj.firstname, ecj.empno;

COMMENT ON VIEW public.rpt_all_employees IS
    'Report 3 (reports.allEmployees): All non-deleted employees (active and separated) with current/last job and department.';

-- 4. Report 4: Employee Job History (reports.empJobHistory)
CREATE OR REPLACE VIEW public.rpt_employee_job_history AS
SELECT
    jh.empno,
    e.lastname,
    e.firstname,
    TRIM(COALESCE(e.lastname, '') || ', ' || COALESCE(e.firstname, '')) AS full_name,
    e.hiredate,
    e.sepdate,
    jh.effdate,
    jh.jobcode,
    j.jobdesc,
    jh.deptcode,
    d.deptname,
    jh.salary
FROM public.jobhistory jh
JOIN public.employee e
  ON e.empno = jh.empno
LEFT JOIN public.job j
  ON j.jobcode = jh.jobcode
LEFT JOIN public.department d
  ON d.deptcode = jh.deptcode
WHERE NOT jh.is_deleted
  AND NOT e.is_deleted
ORDER BY e.lastname, e.firstname, jh.empno, jh.effdate DESC, jh.jobcode DESC;

COMMENT ON VIEW public.rpt_employee_job_history IS
    'Report 4 (reports.empJobHistory): Active job history records joined with employee, job, and department details.';

-- 5. Report 5: Top Customers (reports.topCustomers)
CREATE OR REPLACE FUNCTION public.rpt_top_customers(
    p_start_date date DEFAULT NULL,
    p_end_date   date DEFAULT NULL,
    p_top_n      integer DEFAULT 10
)
RETURNS TABLE(
    rank_no           bigint,
    custno            character varying,
    custname          character varying,
    payterm           character varying,
    transaction_count bigint,
    total_sales       numeric(12,2),
    total_paid        numeric(12,2),
    total_balance     numeric(12,2)
)
LANGUAGE sql
STABLE
AS $$
    WITH filtered_sales AS (
        SELECT
            sb.custno,
            COUNT(sb.transno)                          AS transaction_count,
            COALESCE(SUM(sb.total_amount), 0)::numeric(12,2) AS total_sales,
            COALESCE(SUM(sb.amount_paid), 0)::numeric(12,2)  AS total_paid,
            COALESCE(SUM(sb.balance), 0)::numeric(12,2)      AS total_balance
        FROM public.sales_balances sb
        WHERE (p_start_date IS NULL OR sb.salesdate >= p_start_date)
          AND (p_end_date   IS NULL OR sb.salesdate <= p_end_date)
        GROUP BY sb.custno
    )
    SELECT
        ROW_NUMBER() OVER (ORDER BY fs.total_sales DESC, fs.transaction_count DESC, c.custno ASC) AS rank_no,
        c.custno,
        c.custname,
        c.payterm,
        fs.transaction_count,
        fs.total_sales,
        fs.total_paid,
        fs.total_balance
    FROM filtered_sales fs
    JOIN public.customer c
      ON c.custno = fs.custno
    WHERE NOT c.is_deleted
      AND fs.total_sales > 0
    ORDER BY fs.total_sales DESC, fs.transaction_count DESC, c.custno ASC
    LIMIT GREATEST(COALESCE(p_top_n, 10), 1);
$$;

COMMENT ON FUNCTION public.rpt_top_customers(date, date, integer) IS
    'Report 5 (reports.topCustomers): Ranks active customers by total_sales within an optional date range up to Top N.';

-- 6. Report 6: Top Products (reports.topProducts)
CREATE OR REPLACE FUNCTION public.rpt_top_products(
    p_start_date date DEFAULT NULL,
    p_end_date   date DEFAULT NULL,
    p_top_n      integer DEFAULT 10
)
RETURNS TABLE(
    rank_no        bigint,
    prodcode       character varying,
    description    character varying,
    unit           character varying,
    order_count    bigint,
    total_quantity numeric(12,2),
    total_revenue  numeric(12,2)
)
LANGUAGE sql
STABLE
AS $$
    WITH filtered_lines AS (
        SELECT
            sda.prodcode,
            COUNT(DISTINCT sda.transno)                       AS order_count,
            COALESCE(SUM(sda.quantity), 0)::numeric(12,2)     AS total_quantity,
            COALESCE(SUM(sda.line_amount), 0)::numeric(12,2)  AS total_revenue
        FROM public.salesdetail_amounts sda
        JOIN public.sales s
          ON s.transno = sda.transno
        WHERE NOT s.is_deleted
          AND (p_start_date IS NULL OR s.salesdate >= p_start_date)
          AND (p_end_date   IS NULL OR s.salesdate <= p_end_date)
        GROUP BY sda.prodcode
    )
    SELECT
        ROW_NUMBER() OVER (ORDER BY fl.total_revenue DESC, fl.total_quantity DESC, p.prodcode ASC) AS rank_no,
        p.prodcode,
        p.description,
        p.unit,
        fl.order_count,
        fl.total_quantity,
        fl.total_revenue
    FROM filtered_lines fl
    JOIN public.product p
      ON p.prodcode = fl.prodcode
    WHERE NOT p.is_deleted
      AND fl.total_revenue > 0
    ORDER BY fl.total_revenue DESC, fl.total_quantity DESC, p.prodcode ASC
    LIMIT GREATEST(COALESCE(p_top_n, 10), 1);
$$;

COMMENT ON FUNCTION public.rpt_top_products(date, date, integer) IS
    'Report 6 (reports.topProducts): Ranks active products by historical line revenue within an optional date range up to Top N.';

-- 7. Report 7: Top Sales (reports.topSales)
CREATE OR REPLACE FUNCTION public.rpt_top_sales(
    p_start_date date DEFAULT NULL,
    p_end_date   date DEFAULT NULL,
    p_top_n      integer DEFAULT 10
)
RETURNS TABLE(
    rank_no          bigint,
    transno          character varying,
    salesdate        date,
    custno           character varying,
    custname         character varying,
    empno            character varying,
    salesperson_name text,
    line_count       integer,
    total_amount     numeric(12,2),
    amount_paid      numeric(12,2),
    balance          numeric(12,2),
    payment_status   text
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        ROW_NUMBER() OVER (ORDER BY sb.total_amount DESC, sb.salesdate DESC, sb.transno ASC) AS rank_no,
        sb.transno,
        sb.salesdate,
        sb.custno,
        sb.custname,
        sb.empno,
        sb.salesperson_name,
        sb.line_count,
        sb.total_amount,
        sb.amount_paid,
        sb.balance,
        sb.payment_status
    FROM public.sales_balances sb
    WHERE sb.total_amount > 0
      AND (p_start_date IS NULL OR sb.salesdate >= p_start_date)
      AND (p_end_date   IS NULL OR sb.salesdate <= p_end_date)
    ORDER BY sb.total_amount DESC, sb.salesdate DESC, sb.transno ASC
    LIMIT GREATEST(COALESCE(p_top_n, 10), 1);
$$;

COMMENT ON FUNCTION public.rpt_top_sales(date, date, integer) IS
    'Report 7 (reports.topSales): Ranks active sales transactions by total_amount within an optional date range up to Top N.';

-- 8. Lock down direct PostgREST public API access
REVOKE ALL ON TABLE public.rpt_product_master FROM anon, authenticated;
REVOKE ALL ON TABLE public.rpt_active_employees FROM anon, authenticated;
REVOKE ALL ON TABLE public.rpt_all_employees FROM anon, authenticated;
REVOKE ALL ON TABLE public.rpt_employee_job_history FROM anon, authenticated;
REVOKE ALL ON FUNCTION public.rpt_top_customers(date, date, integer) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.rpt_top_products(date, date, integer) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.rpt_top_sales(date, date, integer) FROM PUBLIC, anon, authenticated;