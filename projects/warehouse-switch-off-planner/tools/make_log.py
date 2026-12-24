"""Writes the invented query log: python tools/make_log.py > src/switchoff/sample/log.csv"""
import csv
import random
import sys
from pathlib import Path

TABLES = Path(__file__).parents[1] / "src/switchoff/sample/tables.csv"
MONTHS = [f"{y}-{m:02}" for y in (2025, 2026) for m in range(1, 13)][10:]
WHOLE = range(1, 13)

# who, months of the year, typical runs a month, statement
READERS = [
    ("Sales dashboard", WHOLE, 880, "SELECT week, branch, net_amount, customers FROM mart.v_sales_week WHERE week >= @from"),
    ("Sales dashboard", WHOLE, 410, "SELECT region, SUM(net_amount) FROM mart.sales_by_day WHERE order_date = @day GROUP BY region"),
    ("Branch managers pack", WHOLE, 96, "SELECT best_customer, net_amount FROM mart.branch_pack WHERE branch = @branch"),
    ("Stock planner app", WHOLE, 5200, "SELECT branch_id, name, qty_on_hand, days_cover FROM mart.v_stock_low"),
    ("Stock planner app", WHOLE, 640,
     "SELECT TOP 100 moved_on, qty_in, qty_out FROM dw.fact_stock WHERE product_id = @p ORDER BY moved_on DESC"),
    ("Finance close", WHOLE, 14, "SELECT * FROM mart.month_end WHERE region = @region"),
    ("Finance close", (1,), 6, "SELECT supplier, amount FROM mart.year_end_accruals ORDER BY amount DESC"),
    ("Finance close", (1,), 3,
     "SELECT branch_id, SUM(qty_counted - qty_expected) FROM dw.fact_counts WHERE counted_on >= @from GROUP BY branch_id"),
    ("Finance close", (2,), 2, "SELECT region, sales_tax FROM mart.tax_pack WHERE tax_year = @year"),
    ("Supplier review", (3, 6, 9, 12), 21, "SELECT name, late_share FROM mart.supplier_score ORDER BY late_share DESC"),
    ("Rebate claims app", (1, 4, 7, 10), 4, "EXEC dbo.build_rebate_claims"),
    ("Rebate claims app", (1, 4, 7, 10), 38, "SELECT name, amount, claim FROM mart.rebate_claims WHERE supplier_id = @s"),
    ("Delivery board", WHOLE, 9100, "SELECT route_id, late, orders_late FROM mart.late_drops WHERE drop_date = CAST(GETDATE() AS date)"),
    ("Pricing analysts", WHOLE, 72, "SELECT name, net_amount, margin FROM mart.margin_by_product WHERE margin < 0"),
    ("Pricing analysts", WHOLE, 11, "EXEC sp_executesql @sql"),
]


def main() -> None:
    rng = random.Random(7)
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["month", "who", "kind", "runs", "statement"])
    tables = [row["table"] for row in csv.DictReader(TABLES.open())]
    for month in MONTHS:
        for who, when, runs, sql in READERS:
            if int(month[5:]) in when:
                out.writerow([month, who, "reader", max(1, round(runs * rng.uniform(0.85, 1.15))), sql])
        for t in tables:
            out.writerow([month, "Row count monitor", "system", 30, f"SELECT COUNT(*) FROM {t}"])


if __name__ == "__main__":
    main()
