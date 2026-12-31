"""Made-up rows of a lender's PostgreSQL tables, and the changes an application team might ship to them."""
import random

STATES = ["IL", "TX", "OH", "GA", "AZ"]
STATUSES = ["current", "late", "paid", "charged_off"]


def base():
    r = random.Random(7)
    customers = [{"customer_id": i, "state": r.choice(STATES)} for i in range(1, 121)]
    loans = []
    for i in range(1, 241):
        month = r.choice(["2026-09", "2026-10", "2026-11"])
        loans.append({"loan_id": i, "customer_id": r.randint(1, 120), "principal": r.randrange(300, 3001, 50),
                      "status": r.choices(STATUSES, [66, 14, 15, 5])[0], "funded_on": f"{month}-{r.randint(1, 28):02d}",
                      "updated_at": 1})
    # change capture delivers a row once per update; silver keeps the newest
    loans += [dict(row, status="paid", updated_at=2) for row in loans[:12] if row["status"] == "current"]
    return {"loans": loans, "customers": customers}


def _newest(row):
    return row["funded_on"] >= "2026-11"


def add_channel(t):
    for row in t["loans"]:
        row["channel"] = "web" if row["loan_id"] % 3 else "app"


def rename_amount(t):
    for row in t["loans"]:
        row["principal_amount"] = row.pop("principal")


def cents(t):
    for row in t["loans"]:
        if _newest(row):
            row["principal"] *= 100


def hardship(t):
    for row in t["loans"]:
        if row["status"] == "late" and row["loan_id"] % 3:
            row["status"] = "hardship_plan"


def move_state(t):
    t["addresses"] = [{"customer_id": c["customer_id"], "state": c.pop("state")} for c in t["customers"]]


CHANGES = {
    "cents": {"label": "Store loan amounts in cents", "apply": cents, "columns": ["loans.principal"],
              "ticket": "New loans from November store principal in cents. Same column, same type.",
              "ddl": "-- no schema change: only the meaning of the values changes\n"
                     "UPDATE loans SET principal = principal * 100 WHERE funded_on >= '2026-11-01';"},
    "hardship": {"label": "Add a hardship-plan loan status", "apply": hardship, "columns": ["loans.status"],
                 "ticket": "Some late borrowers move to a new status, hardship_plan.",
                 "ddl": "ALTER TYPE loan_status ADD VALUE 'hardship_plan';"},
    "rename": {"label": "Rename principal to principal_amount", "apply": rename_amount, "columns": ["loans.principal"],
               "ticket": "Naming cleanup in the loan service.",
               "ddl": "ALTER TABLE loans RENAME COLUMN principal TO principal_amount;"},
    "address": {"label": "Move state to an addresses table", "apply": move_state, "columns": ["customers.state"],
                "ticket": "Customers can now have an address history.",
                "ddl": "CREATE TABLE addresses AS SELECT customer_id, state FROM customers;\n"
                       "ALTER TABLE customers DROP COLUMN state;"},
    "channel": {"label": "Add a sales channel column", "apply": add_channel, "columns": ["loans.channel"],
                "ticket": "Marketing wants to know whether a loan came from web or app.",
                "ddl": "ALTER TABLE loans ADD COLUMN channel text;"},
}
