from __future__ import annotations

# Synthetic requests from a fictional bank onboarding an AI platform that reads workplace processes and suggests automations.
# generic = how many other customers would plausibly want it (0-5); core = needs a change inside the shared product;
# values_only = only the bank's own values (names, ids, endpoints), no new logic.
REQUESTS: list[dict] = [
    {"id": "mask-accounts", "title": "Mask account numbers in process transcripts", "core": True, "generic": 4, "values_only": False, "model": False, "pii": True,
     "plain": "hide customers' account numbers in every recording the platform reads", "owner_area": "ingestion pipeline", "expected": "upstream"},
    {"id": "bank-taxonomy", "title": "Use the bank's own list of 212 process names", "core": False, "generic": 1, "values_only": True, "model": False, "pii": False,
     "plain": "use the bank's own names for its processes", "owner_area": "tenant configuration", "expected": "config"},
    {"id": "vpc-endpoint", "title": "Send model calls to the bank's in-VPC endpoint", "core": True, "generic": 2, "values_only": False, "model": True, "pii": True,
     "plain": "keep every model request inside the bank's own network", "owner_area": "model provider adapter", "expected": "extension"},
    {"id": "splunk-export", "title": "Export audit events to the bank's SIEM in its own format", "core": True, "generic": 2, "values_only": False, "model": False, "pii": False,
     "plain": "send the activity log to the bank's security monitoring tool in the format it expects", "owner_area": "audit exporters", "expected": "extension"},
    {"id": "board-report", "title": "Quarterly hours-saved report in the board's template", "core": False, "generic": 1, "values_only": False, "model": False, "pii": False,
     "plain": "produce the quarterly time-saved report in the layout the board uses", "owner_area": "reporting", "expected": "customer_module"},
    {"id": "approval-step", "title": "Human approval before any automation suggestion reaches branch staff", "core": True, "generic": 5, "values_only": False, "model": False, "pii": False,
     "plain": "make a person approve each suggestion before branch staff see it", "owner_area": "suggestion workflow", "expected": "upstream"},
    {"id": "tuned-ranker", "title": "Swap in the bank's fine-tuned ranking model", "core": False, "generic": 2, "values_only": True, "model": True, "pii": False,
     "plain": "rank suggestions with the model the bank trained itself", "owner_area": "model registry", "expected": "config"},
    {"id": "ticket-migration", "title": "One-off import of 40,000 legacy tickets", "core": False, "generic": 0, "values_only": False, "model": False, "pii": True,
     "plain": "load the bank's old tickets once, so the platform starts with history", "owner_area": "data import", "expected": "customer_module"},
]
BY_ID = {r["id"]: r for r in REQUESTS}

ROUTES = {
    "upstream": {"label": "Upstream to core", "where": "the shared product, behind a feature flag that is off by default", "rule": "needs a core change and at least 3 other customers would want it"},
    "extension": {"label": "Extension point + customer plugin", "where": "a small hook added to core; the bank's code stays in its own package", "rule": "needs a core change but few others would want it"},
    "config": {"label": "Tenant configuration", "where": "the bank's tenant settings; no code change", "rule": "only the bank's own values change"},
    "customer_module": {"label": "Customer-only module", "where": "an isolated package with a named owner and a review date; nothing in core changes", "rule": "new logic that no core change is needed for"},
}

JARGON = ["extension point", "feature flag", "adapter", "SIEM", "VPC", "PII", "SR 11-7", "residency", "plugin", "contract test", "tenant", "upstream", "eval", "hook", "registry"]
