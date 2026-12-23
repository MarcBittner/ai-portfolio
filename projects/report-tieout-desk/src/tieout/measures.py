"""The Bookings measure as SQL, next to the DAX that says the same thing, and the tie-out to NetSuite."""

from __future__ import annotations

import sqlite3

from .warehouse import MONTH

RULES = {
    "closed_won": ("Count closed-won only", "stage = 'Closed Won'",
                   'fact_opportunity[stage] = "Closed Won"'),
    "test": ("Leave out test accounts", "a.is_test = 0", "dim_account[is_test] = FALSE()"),
    "pacific": ("Month by Pacific close date", "strftime('%Y-%m', o.close_utc, '-8 hours') = :month",
                "fact_opportunity[close_date_pacific] >= DATE(2026, 11, 1) && fact_opportunity[close_date_pacific] < DATE(2026, 12, 1)"),
    "dedupe": ("Count each NetSuite order once",
               ("(o.netsuite_order is null or o.opp_id = (select min(d.opp_id) from fact_opportunity d "
                "where d.netsuite_order = o.netsuite_order))"),
               "fact_opportunity[is_first_for_order] = TRUE()"),
}
DEFAULT_RULES: tuple[str, ...] = ("closed_won",)

CAUSES = {
    "not_won": ("Deal not won yet counted as a booking", "Count closed-won deals only."),
    "duplicate": ("Entered twice in Salesforce", "Ask sales operations to close the copy."),
    "month_edge": ("Month differs: UTC date against Pacific date", "Use the Pacific close date in the model."),
    "test": ("Training account counted as a sale", "Filter test accounts in the model."),
    "no_order": ("Closed in Salesforce, no NetSuite order yet", "Send to order entry. It is real, only late."),
    "amount": ("Order amount differs from the opportunity", "Ask the account owner to correct the opportunity."),
}


def _where(rules: set[str]) -> str:
    parts = [RULES[k][1] for k in RULES if k in rules]
    if "pacific" not in rules:
        parts.append("strftime('%Y-%m', o.close_utc) = :month")
    return " and ".join(parts) or "1=1"


def bookings_sql(rules: set[str], region: str | None = None) -> str:
    extra = " and a.region = :region" if region else ""
    return ("select coalesce(sum(o.amount_cents),0) from fact_opportunity o "
            f"join dim_account a using(account_key) where {_where(rules)}{extra}")


def bookings_dax(rules: set[str]) -> str:
    filters = [RULES[k][2] for k in RULES if k in rules]
    if "pacific" not in rules:
        filters.append("fact_opportunity[close_utc] >= DATE(2026, 11, 1) && fact_opportunity[close_utc] < DATE(2026, 12, 1)")
    body = ",\n    ".join(["SUM(fact_opportunity[amount])", *filters])
    return f"Bookings =\nCALCULATE(\n    {body}\n)"


def bookings(db: sqlite3.Connection, rules: set[str], region: str | None = None) -> int:
    return db.execute(bookings_sql(rules, region), {"month": MONTH, "region": region}).fetchone()[0]


def netsuite_total(db: sqlite3.Connection, region: str | None = None) -> int:
    extra = " and a.region = :region" if region else ""
    return db.execute(
        "select coalesce(sum(f.amount_cents),0) from fact_order f join dim_account a using(account_key) "
        f"where a.is_test = 0 and substr(f.order_date,1,7) = :month{extra}",
        {"month": MONTH, "region": region}).fetchone()[0]


def differences(db: sqlite3.Connection, rules: set[str]) -> list[dict]:
    """Every record that makes the report differ from NetSuite, with its signed effect on report minus NetSuite."""
    orders = {r["order_no"]: r for r in db.execute(
        "select f.*, a.account_name from fact_order f join dim_account a using(account_key) "
        "where a.is_test = 0 and substr(f.order_date,1,7) = ?", (MONTH,))}
    counted = db.execute(
        "select o.*, a.account_name, a.is_test from fact_opportunity o join dim_account a using(account_key) "
        f"where {_where(rules)} order by o.opp_id", {"month": MONTH}).fetchall()
    out: list[dict] = []
    seen: set[str] = set()

    def add(cause, record, account, effect):
        out.append({"cause": cause, "record": record, "account": account, "effect_cents": effect})

    for o in counted:
        no, amt = o["netsuite_order"], o["amount_cents"]
        if o["stage"] != "Closed Won":
            add("not_won", o["opp_id"], o["account_name"], amt)
        elif o["is_test"]:
            add("test", o["opp_id"], o["account_name"], amt)
        elif no is None:
            add("no_order", o["opp_id"], o["account_name"], amt)
        elif no in seen:
            add("duplicate", o["opp_id"], o["account_name"], amt)
        elif no not in orders:
            add("month_edge", o["opp_id"], o["account_name"], amt)
        else:
            seen.add(no)
            if amt != orders[no]["amount_cents"]:
                add("amount", o["opp_id"], o["account_name"], amt - orders[no]["amount_cents"])
    for no, f in orders.items():
        if no not in seen:
            add("month_edge", no, f["account_name"], -f["amount_cents"])
    return out


def tie_out(db: sqlite3.Connection, rules: set[str]) -> dict:
    report, source = bookings(db, rules), netsuite_total(db)
    rows = differences(db, rules)
    groups = []
    for key, (label, action) in CAUSES.items():
        hit = [r for r in rows if r["cause"] == key]
        if hit:
            groups.append({"cause": key, "label": label, "action": action, "rows": hit,
                           "effect_cents": sum(r["effect_cents"] for r in hit)})
    unexplained = report - source - sum(r["effect_cents"] for r in rows)
    model_faults = [g["cause"] for g in groups if g["cause"] in ("not_won", "duplicate", "month_edge", "test")]
    return {"month": MONTH, "report_cents": report, "netsuite_cents": source, "gap_cents": report - source,
            "groups": groups, "unexplained_cents": unexplained, "model_faults": model_faults,
            "can_publish": unexplained == 0 and not model_faults, "dax": bookings_dax(rules),
            "sql": bookings_sql(rules)}
