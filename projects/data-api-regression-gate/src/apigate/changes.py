"""The labelled changes and the client workload that is replayed against each."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Request:
    id: str
    caller: str  # anon | org1 | org2
    path: str
    table: str


WORKLOAD = (
    Request("inbox", "org1", "/tickets?select=id,subject,status&order=created_at.desc&limit=20",
            "tickets"),
    Request("open-urgent", "org2",
            "/tickets?select=id,subject,priority&status=eq.open&priority=eq.4"
            "&order=created_at.desc&limit=20", "tickets"),
    Request("one-ticket", "org1", "/tickets?select=id,subject,status&id=eq.200", "tickets"),
    Request("other-org-ticket", "org2", "/tickets?select=id,subject&id=eq.200", "tickets"),
    Request("report", "org1", "/ticket_report?select=id,org_id,status&limit=50", "ticket_report"),
    Request("help-articles", "anon", "/articles?select=id,title&order=id&limit=10", "articles"),
    Request("anon-tickets", "anon", "/tickets?select=id&limit=1", "tickets"),
)

# The report view exists before every change, so a change can break it safely or unsafely.
BASE_SETUP = """
CREATE VIEW ticket_report WITH (security_invoker = true) AS
  SELECT id, org_id, status, priority, created_at FROM tickets ORDER BY id;
GRANT SELECT ON ticket_report TO agent;
"""


@dataclass(frozen=True)
class Change:
    id: str
    title: str
    why: str
    up: str
    down: str
    expect: str  # pass | latency | access | breaking
    rule_fix: str = ""


CHANGES = (
    Change(
        "drop-index", "Drop an index that looks redundant",
        "A cleanup PR: tickets already has a primary key.",
        "DROP INDEX tickets_org_created;",
        "CREATE INDEX tickets_org_created ON tickets (org_id, created_at DESC);",
        "latency",
        "CREATE INDEX tickets_org_created ON tickets (org_id, created_at DESC)",
    ),
    Change(
        "report-view", "Recreate the report view with a new column",
        "A feature PR adds subject to the reporting view.",
        "DROP VIEW ticket_report; CREATE VIEW ticket_report AS "
        "SELECT id, org_id, status, priority, created_at, subject FROM tickets ORDER BY id; "
        "GRANT SELECT ON ticket_report TO agent;",
        "DROP VIEW ticket_report; " + BASE_SETUP,
        "access",
        "ALTER VIEW ticket_report SET (security_invoker = true)",
    ),
    Change(
        "rename-column", "Rename tickets.subject to title",
        "A naming tidy-up. Clients still select subject.",
        "ALTER TABLE tickets RENAME COLUMN subject TO title;",
        "ALTER TABLE tickets RENAME COLUMN title TO subject;",
        "breaking",
        "ALTER TABLE tickets RENAME COLUMN title TO subject",
    ),
    Change(
        "policy-rewrite", "Rewrite the ticket row policy",
        "A refactor inlines the org check into the policy.",
        "ALTER POLICY own_tickets ON tickets USING (org_id::text = "
        "current_setting('request.jwt.claims', true)::json ->> 'org_id');",
        "ALTER POLICY own_tickets ON tickets USING (org_id = (SELECT current_org()));",
        "latency",
        "ALTER POLICY own_tickets ON tickets USING (org_id = (SELECT current_org()))",
    ),
    Change(
        "add-column", "Add a nullable assignee column",
        "An additive change that existing clients should not notice.",
        "ALTER TABLE tickets ADD COLUMN assignee text;",
        "ALTER TABLE tickets DROP COLUMN assignee;",
        "pass",
    ),
)
BY_ID = {c.id: c for c in CHANGES}
