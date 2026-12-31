"""Least privilege: what each role may read. The table endpoint serves only what is listed here."""
from .pipeline import money

TABLES = ["bronze_orders", "bronze_customers", "silver_orders", "quarantine",
          "gold_dim_customer", "gold_dim_product", "gold_fact_sales"]
ROLES = {
    "report_reader": {"label": "Report reader", "tables": ["gold_dim_product", "gold_fact_sales"], "mask": []},
    "analyst": {"label": "Analyst", "tables": ["silver_orders", "quarantine", "gold_dim_customer",
                                                "gold_dim_product", "gold_fact_sales"], "mask": ["email"]},
    "engineer": {"label": "Data engineer", "tables": TABLES, "mask": []},
}


def read(run, role, table):
    rule = ROLES[role]
    if table not in rule["tables"]:
        return {"allowed": False, "reason": f"{rule['label']} has no read grant on {table}"}
    if role == "report_reader" and not run.published:
        return {"allowed": False, "reason": "The load is held: report readers see nothing from it"}
    rows = run.all(f"SELECT * FROM {table} LIMIT 200")
    for r in rows:
        for column in rule["mask"]:
            if r.get(column):
                r[column] = "masked"
        for column in [c for c in r if c.endswith("cents")]:
            value = r.pop(column)
            r[column.replace("amount_cents", "amount")] = None if value is None else money(value)
    return {"allowed": True, "masked": rule["mask"], "rows": rows}
