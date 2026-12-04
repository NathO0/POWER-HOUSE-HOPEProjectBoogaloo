#!/usr/bin/env python3
"""S2-DBA-06: does the customer/product search use its indexes, and how fast is it with a realistic amount of data?

Usage:  python db/test_search_performance.py [--rows 50000]

The real tables only hold a few dozen rows, which is too few for PostgreSQL to bother with indexes. So this script
makes TEMPORARY copies of customer, product and pricehist (with the same columns and the same indexes, copied from the
real tables), fills them with generated rows, times the search queries, and then ROLLS EVERYTHING BACK.
Nothing is saved, and the real tables are never touched. It needs DATABASE_URL in .env and S2-DBA-01 applied.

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
        elif re.search(r"Scan (on|using) ", line):      # "Seq Scan on t", "Bitmap Heap Scan on t", "Index Scan using i on t"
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

    def run(sql, params=None, plain=False):
        """EXPLAIN ANALYZE a query; plain=True forbids index scans so we see the no-index cost."""
        flag = "off" if plain else "on"
        for setting in ("enable_bitmapscan", "enable_indexscan", "enable_indexonlyscan"):
            cur.execute(f"set local {setting} = {flag}")
        cur.execute("explain (analyze, costs off) " + sql, params)
        return parse_plan([row[0] for row in cur.fetchall()])

    results = []   # (label, ms_with_indexes, ms_plain, scans_with_indexes, used_index)

    try:
        print(f"Building temporary copies with {n_cust} customers, {n_prod} products, {n_prod * 3} price rows ...")
        for t in ("customer", "product", "pricehist"):
            cur.execute(f"create temp table perf_{t} (like {t} including all) on commit drop")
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
        for t in ("customer", "product", "pricehist"):
            cur.execute(f"analyze perf_{t}")

        cur.execute("select left(md5('777'), 6), left(md5((777 * 3)::text), 6)")
        rare_cust, rare_prod = cur.fetchone()

        cust_sql = ("select custno, custname, address, payterm from perf_customer where not is_deleted "
                    "and (custno ilike %s or custname ilike %s or address ilike %s) order by custno")
        prod_sql = ("select prodcode, description, unit from perf_product where not is_deleted "
                    "and (prodcode ilike %s or description ilike %s) order by prodcode")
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
        ]
        for label, sql, n_params, pattern in cases:
            params = (pattern,) * n_params
            scans, ms = run(sql, params)
            _, ms_plain = run(sql, params, plain=True)
            results.append((label, ms, ms_plain, scans, uses_index(scans)))
        scans, ms = run(price_page_sql)
        _, ms_plain = run(price_page_sql, plain=True)
        results.append(("product list: price for 50 products", ms, ms_plain, scans, uses_index(scans)))
    finally:
        conn.rollback()
        conn.close()

    print(f"\n{'test':46} {'indexes':>10} {'no index':>10} {'faster':>8}   index used?")
    print("-" * 92)
    for label, ms, ms_plain, scans, used in results:
        faster = f"{ms_plain / ms:.0f}x" if ms and ms > 0 else "-"
        print(f"{label:46} {ms:>8.1f}ms {ms_plain:>8.1f}ms {faster:>8}   {'yes' if used else 'no'}")

    by_label = {r[0]: r for r in results}
    rare = next(r for r in results if r[0].startswith("customer search, rare"))
    price = by_label["product list: price for 50 products"]
    short = by_label["customer search, 1 character 'a'"]
    checks = [
        ("A rare customer search uses an index", rare[4]),
        ("The price lookup for a product list uses the price index", price[4]),
    ]
    print()
    for text, ok in checks:
        print(("PASS  " if ok else "FAIL  ") + text)
    print(f"INFO  A 1-character search {'did NOT use' if not short[4] else 'used'} an index "
          "(trigram indexes need at least 3 characters).")
    print("\nNothing was saved: the temporary tables were rolled back.")
    sys.exit(0 if all(ok for _, ok in checks) else 1)


if __name__ == "__main__":
    main()
