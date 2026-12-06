#!/usr/bin/env python3
"""S2-DBA-06 and S3-DBA-06: do the customer, product and employee searches (and the price and current-job lookups)
use their indexes, and how fast are they with a realistic amount of data?

Usage:  python db/test_search_performance.py [--rows 50000]

The real tables only hold a few dozen rows, which is too few for PostgreSQL to bother with indexes. So this script
makes TEMPORARY copies of customer, product, pricehist, employee and jobhistory (with the same columns and the same
indexes, copied from the real tables), fills them with generated rows, times the search queries, and then ROLLS EVERYTHING BACK.
Nothing is saved, and the real tables are never touched. It needs DATABASE_URL in .env and S2-DBA-01, S3-DBA-02 and S3-DBA-06 applied.

Exit code 0 = the checks passed, 1 = a check failed.
"""
import argparse
import os
import re
import sys

import psycopg2
from dotenv import load_dotenv


def parse_plan(lines):
    """Return (scan_nodes, milliseconds) from EXPLAIN ANALYZE output lines."""
    scans, ms = [], None
    for line in lines:
        m = re.search(r"Execution Time:\s*([\d.]+)\s*ms", line)
        if m:
            ms = float(m.group(1))
        elif re.search(r"Scan( Backward)? (on|using) ", line):   # "Seq Scan on t", "Index Scan using i on t", "Index Scan Backward using i on t"
            node = re.sub(r"\s*\(.*$", "", line).strip()
            node = re.sub(r"^->\s*", "", node)
            scans.append(node)
    return scans, ms


def uses_index(scans):
    return any("Index Scan" in s or "Index Only Scan" in s for s in scans)


def main():
    parser = argparse.ArgumentParser(description="Search performance check (rolled back).")
    parser.add_argument("--rows", type=int, default=50000, help="generated customers (default 50000)")
    args = parser.parse_args()
    if args.rows < 1000:
        sys.exit("--rows must be at least 1000.")

    load_dotenv()
    url = os.environ.get("DATABASE_URL")
    if not url:
        sys.exit("DATABASE_URL is missing. Copy .env.example to .env and fill it in.")

    conn = psycopg2.connect(url)
    cur = conn.cursor()
    n_cust, n_prod = args.rows, max(args.rows // 2, 500)
    n_emp = max(args.rows // 2, 500)

    def run(sql, params=None, plain=False):
        """EXPLAIN ANALYZE a query; plain=True forbids index scans so we see the no-index cost."""
        flag = "off" if plain else "on"
        for setting in ("enable_bitmapscan", "enable_indexscan", "enable_indexonlyscan"):
            cur.execute(f"set local {setting} = {flag}")
        cur.execute("explain (analyze, costs off) " + sql, params)
        return parse_plan([row[0] for row in cur.fetchall()])

    results = []   # (label, ms_with_indexes, ms_plain, scans_with_indexes, used_index)
    idx = {}       # temporary table -> index definitions copied from the real table

    try:
        print(f"Building temporary copies with {n_cust} customers, {n_prod} products, {n_prod * 3} price rows, "
              f"{n_emp} employees, {n_emp * 3} job history rows ...")
        for t in ("customer", "product", "pricehist", "employee", "jobhistory"):
            cur.execute(f"create temp table perf_{t} (like {t} including all) on commit drop")
        cur.execute("select tablename, indexdef from pg_indexes where tablename like 'perf\\_%'")
        for tname, idef in cur.fetchall():
            idx.setdefault(tname, []).append(idef)
        cur.execute(f"""insert into perf_customer (custno, custname, address, payterm, is_deleted)
            select lpad(to_hex(g), 5, '0'), left(md5(g::text), 12) || ' Inc',
                   left(md5((g * 7)::text), 20) || ' Main St',
                   (array['COD','30D','45D'])[1 + mod(g, 3)], mod(g, 50) = 0
              from generate_series(1, {n_cust}) g""")
        cur.execute(f"""insert into perf_product (prodcode, description, unit, is_deleted)
            select lpad(to_hex(g), 6, '0'), left(md5((g * 3)::text), 14) || ' Widget',
                   (array['pc','ea','mtr','pkg','ltr'])[1 + mod(g, 5)], mod(g, 50) = 0
              from generate_series(1, {n_prod}) g""")
        cur.execute("""insert into perf_pricehist (effdate, prodcode, unitprice)
            select d.effdate, p.prodcode, d.price from perf_product p
              cross join (values (date '2024-01-01', 10.00), (date '2025-06-01', 12.00),
                                 (date '2026-06-01', 14.00)) as d(effdate, price)""")
        cur.execute(f"""insert into perf_employee (empno, lastname, firstname, gender, birthdate, hiredate, is_deleted)
            select lpad(to_hex(g), 5, '0'), left(md5(g::text), 12), left(md5((g * 5)::text), 10),
                   (array['M','F'])[1 + mod(g, 2)], date '1990-01-01', date '2020-01-01', mod(g, 50) = 0
              from generate_series(1, {n_emp}) g""")
        cur.execute("""insert into perf_jobhistory (empno, jobcode, effdate, salary, deptcode)
            select e.empno, d.jobcode, d.effdate, 30000, 'D01' from perf_employee e
              cross join (values ('J001', date '2020-01-01'), ('J002', date '2022-06-01'),
                                 ('J003', date '2024-09-01')) as d(jobcode, effdate)""")
        for t in ("customer", "product", "pricehist", "employee", "jobhistory"):
            cur.execute(f"analyze perf_{t}")

        cur.execute("select left(md5('777'), 6), left(md5((777 * 3)::text), 6), left(md5('777'), 6)")
        rare_cust, rare_prod, rare_emp = cur.fetchone()

        cust_sql = ("select custno, custname, address, payterm from perf_customer where not is_deleted "
                    "and (custno ilike %s or custname ilike %s or address ilike %s) order by custno")
        prod_sql = ("select prodcode, description, unit from perf_product where not is_deleted "
                    "and (prodcode ilike %s or description ilike %s) order by prodcode")
        emp_sql = ("select empno, lastname, firstname from perf_employee where not is_deleted "
                   "and (empno ilike %s or lastname ilike %s or firstname ilike %s) order by lastname, firstname")
        job_page_sql = ("select e.empno, (select jh.jobcode from perf_jobhistory jh where jh.empno = e.empno "
                        "and jh.effdate <= current_date and not jh.is_deleted "
                        "order by jh.effdate desc, jh.jobcode desc limit 1) as jobcode "
                        "from perf_employee e where not e.is_deleted order by e.lastname limit 50")
        price_page_sql = ("select p.prodcode, p.description, (select h.unitprice from perf_pricehist h "
                          "where h.prodcode = p.prodcode and h.effdate <= current_date and not h.is_deleted "
                          "order by h.effdate desc limit 1) as unitprice "
                          "from perf_product p where not p.is_deleted order by p.prodcode limit 50")

        cases = [
            (f"customer search, rare text '{rare_cust}'", cust_sql, 3, f"%{rare_cust}%"),
            ("customer search, 3 characters 'a9c'", cust_sql, 3, "%a9c%"),
            ("customer search, no match 'zzz'", cust_sql, 3, "%zzz%"),
            ("customer search, 1 character 'a'", cust_sql, 3, "%a%"),
            (f"product search, rare text '{rare_prod}'", prod_sql, 2, f"%{rare_prod}%"),
            ("product search, no match 'zzz'", prod_sql, 2, "%zzz%"),
            ("product search, 1 character 'a'", prod_sql, 2, "%a%"),
            (f"employee search, rare text '{rare_emp}'", emp_sql, 3, f"%{rare_emp}%"),
            ("employee search, no match 'zzz'", emp_sql, 3, "%zzz%"),
            ("employee search, 1 character 'a'", emp_sql, 3, "%a%"),
        ]
        for label, sql, n_params, pattern in cases:
            params = (pattern,) * n_params
            scans, ms = run(sql, params)
            _, ms_plain = run(sql, params, plain=True)
            results.append((label, ms, ms_plain, scans, uses_index(scans)))
        scans, ms = run(price_page_sql)
        _, ms_plain = run(price_page_sql, plain=True)
        results.append(("product list: price for 50 products", ms, ms_plain, scans, uses_index(scans)))
        scans, ms = run(job_page_sql)
        _, ms_plain = run(job_page_sql, plain=True)
        results.append(("employee list: current job for 50 employees", ms, ms_plain, scans, uses_index(scans)))
    finally:
        conn.rollback()
        conn.close()

    if idx:
        print("\nIndexes copied from the real tables:")
        for tname in sorted(idx):
            trgm = sum("gin_trgm_ops" in d for d in idx[tname])
            print(f"  {tname[5:]:12} {len(idx[tname])} index(es), {trgm} trigram search index(es)")

    print(f"\n{'test':46} {'indexes':>10} {'no index':>10} {'faster':>8}   index used?")
    print("-" * 92)
    for label, ms, ms_plain, scans, used in results:
        faster = f"{ms_plain / ms:.0f}x" if ms and ms > 0 else "-"
        print(f"{label:46} {ms:>8.1f}ms {ms_plain:>8.1f}ms {faster:>8}   {'yes' if used else 'no'}")

    by_label = {r[0]: r for r in results}
    rare = next(r for r in results if r[0].startswith("customer search, rare"))
    price = by_label["product list: price for 50 products"]
    short = by_label["customer search, 1 character 'a'"]
    rare_e = next(r for r in results if r[0].startswith("employee search, rare"))
    job = by_label["employee list: current job for 50 employees"]
    def trgm(tname):
        return sum("gin_trgm_ops" in d for d in idx.get(tname, []))

    def hint(result):
        """Say WHY a check failed when the cause is a missing migration."""
        name = result[0]
        if name.startswith("customer search") and "perf_customer" in idx and trgm("perf_customer") < 3:
            return "The real customer table has only %d of 3 search indexes. Apply 20261104000100_customer_product_indexes.sql." % trgm("perf_customer")
        if name.startswith("employee search") and "perf_employee" in idx and trgm("perf_employee") < 3:
            return "The real employee table has only %d of 3 search indexes. Apply 20261111000100_employee_search_indexes.sql." % trgm("perf_employee")
        if name.startswith("product list") and "perf_pricehist" in idx and not any("(prodcode, effdate" in d for d in idx["perf_pricehist"]):
            return "The real pricehist table has no (prodcode, effdate) index. Apply 20261104000100_customer_product_indexes.sql."
        return "The planner did not choose an index here. Copy this output to the DB Admin (see the S3-DBA-06 addendum)."

    checks = [
        ("A rare customer search uses an index", rare[4], rare),
        ("The price lookup for a product list uses the price index", price[4], price),
        ("A rare employee search uses an index", rare_e[4], rare_e),
        ("The current-job lookup for an employee list uses an index", job[4], job),
    ]
    print()
    for text, ok, result in checks:
        print(("PASS  " if ok else "FAIL  ") + text)
        if not ok:
            print("      " + hint(result))
            print("      The planner chose: " + (" | ".join(result[3]) if result[3] else "(nothing recorded)"))
    print(f"INFO  A 1-character search {'did NOT use' if not short[4] else 'used'} an index "
          "(trigram indexes need at least 3 characters).")
    print("\nNothing was saved: the temporary tables were rolled back.")
    sys.exit(0 if all(ok for _, ok, _ in checks) else 1)


if __name__ == "__main__":
    main()
