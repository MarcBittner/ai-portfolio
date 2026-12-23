"""The three reports: what each legacy job says, what the shared model says, and every reason they differ."""

import os
from decimal import Decimal
from pathlib import Path

STORE = "from raw.store_orders where strftime(ordered_at, '%Y-%m') = $month"
MARKET = "from raw.market_orders where strftime(ordered_at, '%Y-%m') = $month"
INVOICES = "from raw.erp_invoices where strftime(invoice_date, '%Y-%m') = $month"
REFUNDS = "from raw.refunds where strftime(refund_date, '%Y-%m') = $month"

SHELF = "from raw.retail_sellthrough where strftime(week_start, '%Y-%m') = $month"
SHELF_OVER_INVOICE = f"select (select sum(shelf_sales_usd) {SHELF}) - (select sum(amount_usd) {INVOICES})"

# Each line is (reason, SQL). The SQL returns how much that reason adds to the legacy number.
REPORTS = {
    "board_deck": {
        "title": "Board deck",
        "question": "Total revenue for the month",
        "channels": ["online store", "marketplace", "retail"],
        "bridge": [
            ("Sales tax counted as revenue", f"select sum(tax_usd) {STORE} and not is_test"),
            ("Shipping charges counted as revenue", f"select sum(shipping_usd) {STORE} and not is_test"),
            ("Staff test orders counted",
             f"select sum(gross_usd - discount_usd + tax_usd + shipping_usd) {STORE} and is_test"),
            ("Marketplace fees netted off (they are a cost)", f"select -sum(fee_usd) {MARKET}"),
            ("Retailer deductions not taken off", f"select sum(deduction_usd) {INVOICES}"),
            ("Refunds not taken off", f"select sum(amount_usd) {REFUNDS}"),
        ],
    },
    "retail_report": {
        "title": "Retail report",
        "question": "Retail revenue for the month",
        "channels": ["retail"],
        "bridge": [
            ("Shelf price used instead of what retailers are invoiced", SHELF_OVER_INVOICE),
            ("Retailer deductions not taken off", f"select sum(deduction_usd) {INVOICES}"),
        ],
    },
    "marketing_dashboard": {
        "title": "Marketing dashboard",
        "question": "Online revenue, for return on ad spend",
        "channels": ["online store", "marketplace"],
        "bridge": [
            ("Discounts not taken off", f"select sum(discount_usd) {STORE} and not is_test"),
            ("Staff test orders counted", f"select sum(gross_usd) {STORE} and is_test"),
            ("Refunds not taken off", f"select sum(amount_usd) {REFUNDS}"),
        ],
    },
}


def legacy_dir() -> Path:
    return Path(os.environ.get("LEGACY_DIR") or Path(__file__).parents[2] / "legacy")


def scalar(wh, sql: str, month: str) -> Decimal:
    params = {"month": month} if "$month" in sql else None
    return wh.execute(sql, params).fetchone()[0] or Decimal(0)


def modeled(wh, channels: list[str], month: str) -> Decimal | None:
    marks = ", ".join(f"'{c}'" for c in channels)
    return scalar(wh, f"select sum(net_revenue_usd) from published.revenue_monthly where month = $month"
                      f" and channel in ({marks})", month)


def compare(wh, month: str, retired: set[str]) -> list[dict]:
    spend = scalar(wh, "select spend_usd from raw.ad_spend where month = $month", month)
    out = []
    for key, spec in REPORTS.items():
        sql = (legacy_dir() / f"{key}.sql").read_text()
        legacy = scalar(wh, sql, month)
        shared = modeled(wh, spec["channels"], month)
        bridge = [{"reason": reason, "usd": float(scalar(wh, q, month))} for reason, q in spec["bridge"]]
        unexplained = legacy - shared - sum(Decimal(str(b["usd"])) for b in bridge)
        card = {
            "key": key, "title": spec["title"], "question": spec["question"], "retired": key in retired,
            "legacy_usd": float(legacy), "model_usd": float(shared), "bridge": bridge,
            "unexplained_usd": float(unexplained), "legacy_sql": sql,
        }
        if key == "marketing_dashboard":
            card["ad_spend_usd"] = float(spend)
            card["legacy_roas"] = round(float(legacy / spend), 2)
            card["model_roas"] = round(float(shared / spend), 2)
        out.append(card)
    return out
