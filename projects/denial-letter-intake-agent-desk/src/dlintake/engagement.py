from __future__ import annotations

PHASES = [
    ("Discovery", "Pre-sales demo on the client's own denial inbox; agree the one document type to automate first", "Scope note signed by the operations lead"),
    ("Requirements", "Collect real samples of each letter and fax, map each system and what the agent may change", "Integration inventory"),
    ("Design", "Extraction first, then read-only tools; every write goes through a named approver", "Tool policy and data-flow diagram"),
    ("Integration", "Connect the inbox, EHR, claims, pharmacy and CRM behind one tool layer", "Passing contract tests per system"),
    ("Go-live", "Run the checklist with the client's security and compliance leads", "Signed go-live checklist"),
    ("Post-launch", "Review overrides weekly; turn repeats into platform components", "Weekly readout and backlog"),
]

CHECKS = [
    ("phi", "PHI is masked in every trace, log, stored extraction and model prompt", "security"),
    ("minimum", "Each tool returns only the fields the workflow needs", "security"),
    ("writes", "Every write names an approver role and is logged", "compliance"),
    ("audit", "The audit log is tamper-evident and exportable", "compliance"),
    ("fallback", "When a system is down the agent says so and hands the case to a person", "operations"),
    ("runbook", "Operations staff have a runbook and an override path", "operations"),
    ("lowconf", "Documents the extractor cannot read with confidence go to a person, never to a guess", "operations"),
    ("baseline", "A baseline for hours per case was measured before launch", "executive sponsor"),
]
BLOCKING = {"phi", "minimum", "writes", "audit", "lowconf"}


def readiness(done: list[str]) -> dict:
    ids = {c[0] for c in CHECKS}
    done_set = set(done) & ids
    missing_blocking = sorted(BLOCKING - done_set)
    missing = [c[1] for c in CHECKS if c[0] not in done_set]
    verdict = "NOT READY" if missing_blocking else ("READY WITH OPEN ITEMS" if missing else "READY")
    return {"verdict": verdict, "blocking_open": missing_blocking, "open": missing, "done": len(done_set), "total": len(CHECKS)}


COMPONENTS = {
    "already resolved": "Letter-vs-system reconciliation that closes stale denials without a person",
    "unreadable document": "Intake quality gate with a re-scan request back to the sender",
    "authorization expired": "Authorization-expiry watcher that opens a renewal 14 days before the end date",
    "diagnosis missing on order": "Order completeness check at signing, before the claim is built",
    "address mismatch": "Address reconciliation between CRM and pharmacy on every fill",
    "eligibility lapsed": "Eligibility re-check before each refill cycle",
    "order unsigned": "Signature reminder routed to the prescriber's inbox",
}

MINUTES = {"already resolved": 12, "unreadable document": 0, "authorization expired": 40, "diagnosis missing on order": 25, "address mismatch": 20, "eligibility lapsed": 35, "order unsigned": 15}
