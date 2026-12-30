from .contract import STATUSES, Contract


def expectations(c: Contract) -> str:
    """The same contract as Databricks Lakeflow declarative pipeline SQL. Generated text; this demo has no workspace."""
    age = f"datediff(DATE'{c.file_date}', try_cast(service_date AS DATE))"
    amount = "try_cast(amount AS DECIMAL(14,2))"
    rules = [("amount_in_range", f"{amount} IS NOT NULL AND {amount} BETWEEN 0 AND {c.max_amount:.2f}")]
    if c.require_ids:
        ids = ("claim_id", "member_id", "provider_id")
        rules.append(("ids_present", " AND ".join(f"nullif(trim({k}), '') IS NOT NULL" for k in ids)))
    if c.known_status:
        rules.append(("known_status", "coalesce(lower(status) IN (" + ", ".join(f"'{s}'" for s in STATUSES) + "), false)"))
    if c.date_window:
        rules.append(("service_date_in_window", f"coalesce({age} BETWEEN 0 AND {c.max_age_days}, false)"))
    valid = " AND\n    ".join(f"({expr})" for _, expr in rules)
    constraints = ",\n  ".join(f"CONSTRAINT {n} EXPECT ({expr}) ON VIOLATION DROP ROW" for n, expr in rules)
    dedupe = "\n  QUALIFY row_number() OVER (PARTITION BY claim_id ORDER BY _line) = 1" if c.unique_claim else ""
    return f"""-- claims_bronze holds the file as received, with _line, its line number.
CREATE OR REFRESH MATERIALIZED VIEW claims_quarantine AS
  SELECT * FROM claims_bronze WHERE NOT (
    {valid});

CREATE OR REFRESH MATERIALIZED VIEW claims_valid (
  {constraints}
) AS SELECT * FROM claims_bronze;

CREATE OR REFRESH MATERIALIZED VIEW claims_silver AS
  SELECT * FROM claims_valid{dedupe};

CREATE OR REFRESH MATERIALIZED VIEW claims_gold_by_provider AS
  SELECT provider_id, count(*) AS claims,
         sum(try_cast(amount AS DECIMAL(14,2))) AS billed
  FROM claims_silver GROUP BY provider_id;
"""


def clean(s: str, limit: int = 200) -> str:
    return " ".join(s.split())[:limit].replace("<", "(").replace(">", ")").replace("`", "'")


def runbook(r: dict, c: Contract, approver: str, asks: list[str], release_id: str) -> str:
    rules = [f"- Amount between 0 and {c.max_amount:,.2f}"]
    if c.require_ids:
        rules.append("- Claim, member and provider ids present")
    if c.unique_claim:
        rules.append("- One row per claim id; later repeats are quarantined")
    if c.known_status:
        rules.append(f"- Status is one of {', '.join(STATUSES)}")
    if c.date_window:
        rules.append(f"- Service date within {c.max_age_days} days before {c.file_date}")
    switches = [("ids", c.require_ids), ("unique claim", c.unique_claim), ("status", c.known_status), ("date window", c.date_window)]
    off = [n for n, on in switches if not on]
    risks = [f"- {n} row(s) quarantined: {why}. Owner: sender. Ask for a corrected file." for why, n in r["reason_counts"].items()]
    if off:
        risks.append(f"- Rules switched off for this release: {', '.join(off)}. Owner: us.")
    new = [f"- {clean(a)} (not in the agreed scope; needs a change request and the lead's sign-off)" for a in asks if a.strip()]
    return "\n".join(
        [
            f"# Claims feed handoff, release {release_id}",
            "",
            f"Approved by: {clean(approver, 80)}",
            f"Rows: {r['bronze']['rows']} received, {r['silver']['rows']} released, {len(r['quarantine'])} quarantined.",
            f"Released amount: {r['silver']['total']:,.2f}",
            "",
            "## Contract",
            *rules,
            f"- Stop the release above {c.max_quarantine_pct:g}% quarantined, or when control totals differ",
            "",
            "## Running it",
            "1. Load the file and enter the sender's row count and amount total.",
            "2. If a check fails, do not release. Send the quarantine list to the sender.",
            "3. If all checks pass, a named person approves. A file that was released cannot be released twice.",
            "",
            "## Open risks",
            *(risks or ["- None found in this file."]),
            "",
            "## Requests outside this workstream",
            *(new or ["- None recorded."]),
            "",
        ]
    )
