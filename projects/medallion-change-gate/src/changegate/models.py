"""The silver and gold models, their tests, and the repaired silver SQL for each change."""

SILVER_LOANS = """SELECT loan_id, customer_id, {amount} AS principal_usd, {status} AS status,
       substr(funded_on, 1, 7) AS month
FROM (SELECT *, row_number() OVER (PARTITION BY loan_id ORDER BY updated_at DESC) AS n FROM bronze_loans)
WHERE n = 1"""

SILVER_CUSTOMERS = "SELECT customer_id, state FROM {table}"

GOLD = {
    "gold_funded_by_month": """SELECT month, count(*) AS loans, CAST(sum(principal_usd) AS INTEGER) AS funded_usd
FROM silver_loans GROUP BY month ORDER BY month""",
    "gold_late_rate_by_state": """SELECT c.state, count(*) AS open_loans,
       round(100.0 * sum(l.status = 'late') / count(*), 1) AS late_pct
FROM silver_loans l JOIN silver_customers c USING (customer_id)
WHERE l.status <> 'paid' AND l.status <> 'charged_off' GROUP BY c.state ORDER BY c.state""",
}

# every test is a query for the rows that break it
TESTS = [
    ("loan_id is unique", "SELECT loan_id FROM silver_loans GROUP BY loan_id HAVING count(*) > 1"),
    ("status is a known value", "SELECT loan_id, status FROM silver_loans "
                                "WHERE status NOT IN ('current', 'late', 'paid', 'charged_off')"),
    ("principal is between 300 and 3,000 dollars", "SELECT loan_id, principal_usd FROM silver_loans "
                                                   "WHERE principal_usd NOT BETWEEN 300 AND 3000"),
    ("every loan has a customer state", "SELECT l.loan_id FROM silver_loans l LEFT JOIN silver_customers c "
                                        "USING (customer_id) WHERE c.state IS NULL"),
]

# column -> the silver column it feeds, the gold models that read it, and who reads those
LINEAGE = {
    "loans.principal": ("silver_loans.principal_usd", ["gold_funded_by_month"], ["Finance month-end report"]),
    "loans.status": ("silver_loans.status", ["gold_late_rate_by_state"], ["Risk weekly review", "Collections queue"]),
    "customers.state": ("silver_customers.state", ["gold_late_rate_by_state"], ["Risk weekly review"]),
    "loans.channel": (None, [], []),
}

PLAIN = {"amount": "principal", "status": "status", "table": "bronze_customers"}

FIXES = {
    "cents": ({"amount": "CASE WHEN funded_on >= '2026-11-01' THEN principal / 100 ELSE principal END"},
              "Convert cents to dollars in silver from the cut-over date, so gold keeps one unit."),
    "hardship": ({"status": "CASE status WHEN 'hardship_plan' THEN 'late' ELSE status END"},
                 "Count hardship plans as late until the risk team decides otherwise."),
    "rename": ({"amount": "principal_amount"}, "Read the new name in silver. Gold and the reports do not change."),
    "address": ({"table": "bronze_addresses"}, "Point the silver customer model at the new table."),
    "channel": ({}, "Nothing to repair."),
}
