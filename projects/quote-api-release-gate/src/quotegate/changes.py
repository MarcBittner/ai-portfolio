"""The labelled changes and the client workload that is replayed against each."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Request:
    id: str
    caller: str  # anon | agency1 | agency2
    path: str
    table: str


WORKLOAD = (
    Request("recent-quotes", "agency1",
            "/quotes?select=id,address,status&order=created_at.desc&limit=20", "quotes"),
    Request("high-risk-drafts", "agency2",
            "/quotes?select=id,address,risk_tier&status=eq.draft&risk_tier=eq.4"
            "&order=created_at.desc&limit=20", "quotes"),
    Request("one-quote", "agency1", "/quotes?select=id,address,status&id=eq.200", "quotes"),
    Request("other-agency-quote", "agency2", "/quotes?select=id,address&id=eq.200", "quotes"),
    Request("premiums", "agency1", "/quote_prices?select=id,agency_id,premium&order=id&limit=50",
            "quote_prices"),
    Request("report", "agency1", "/quote_report?select=id,agency_id,status&limit=50",
            "quote_report"),
    Request("coverage-guides", "anon", "/coverage_guides?select=id,title&order=id&limit=10",
            "coverage_guides"),
    Request("anon-quotes", "anon", "/quotes?select=id&limit=1", "quotes"),
)


def price_view(premium: str) -> str:
    return ("CREATE OR REPLACE VIEW quote_prices WITH (security_invoker = true) AS "
            f"SELECT id, agency_id, {premium} AS premium FROM quotes")


PREMIUM = "round(base_premium * (1 + wind_load), 2)"

# Both views exist before every change, so a change can break them safely or unsafely.
REPORT_VIEW = """
CREATE VIEW quote_report WITH (security_invoker = true) AS
  SELECT id, agency_id, status, risk_tier, created_at FROM quotes ORDER BY id;
GRANT SELECT ON quote_report TO agent;
"""
BASE_SETUP = REPORT_VIEW + price_view(PREMIUM) + ";\nGRANT SELECT ON quote_prices TO agent;\n"


@dataclass(frozen=True)
class Change:
    id: str
    title: str
    why: str
    up: str
    down: str
    expect: str  # pass | latency | access | breaking | data
    rule_fix: str = ""


CHANGES = (
    Change(
        "premium-rounding", "Refactor the premium calculation",
        "A pricing tidy-up rounds the wind load first. Same columns, same status codes.",
        price_view("round(base_premium * (1 + round(wind_load, 1)), 2)") + ";",
        price_view(PREMIUM) + ";",
        "data",
        price_view(PREMIUM),
    ),
    Change(
        "report-view", "Recreate the report view with a new column",
        "A feature PR adds the property address to the reporting view.",
        "DROP VIEW quote_report; CREATE VIEW quote_report AS "
        "SELECT id, agency_id, status, risk_tier, created_at, address FROM quotes ORDER BY id; "
        "GRANT SELECT ON quote_report TO agent;",
        "DROP VIEW quote_report; " + REPORT_VIEW,
        "access",
        "ALTER VIEW quote_report SET (security_invoker = true)",
    ),
    Change(
        "drop-index", "Drop an index that looks redundant",
        "A cleanup PR: quotes already has a primary key.",
        "DROP INDEX quotes_agency_created;",
        "CREATE INDEX quotes_agency_created ON quotes (agency_id, created_at DESC);",
        "latency",
        "CREATE INDEX quotes_agency_created ON quotes (agency_id, created_at DESC)",
    ),
    Change(
        "rename-column", "Rename quotes.address to property_address",
        "A naming tidy-up. Clients still select address.",
        "ALTER TABLE quotes RENAME COLUMN address TO property_address;",
        "ALTER TABLE quotes RENAME COLUMN property_address TO address;",
        "breaking",
        "ALTER TABLE quotes RENAME COLUMN property_address TO address",
    ),
    Change(
        "policy-rewrite", "Rewrite the quote row policy",
        "A refactor inlines the agency check into the policy.",
        "ALTER POLICY own_quotes ON quotes USING (agency_id::text = "
        "current_setting('request.jwt.claims', true)::json ->> 'agency_id');",
        "ALTER POLICY own_quotes ON quotes USING (agency_id = (SELECT current_agency()));",
        "latency",
        "ALTER POLICY own_quotes ON quotes USING (agency_id = (SELECT current_agency()))",
    ),
    Change(
        "add-column", "Add a nullable underwriter note column",
        "An additive change that existing clients should not notice.",
        "ALTER TABLE quotes ADD COLUMN underwriter_note text;",
        "ALTER TABLE quotes DROP COLUMN underwriter_note;",
        "pass",
    ),
)
BY_ID = {c.id: c for c in CHANGES}
