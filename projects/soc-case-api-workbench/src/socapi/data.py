"""Synthetic data: two tenants, their alerts, analyst notes and the API consumers."""

TENANTS = {"harbor-bank": "Harbor Bank", "lumen-health": "Lumen Health"}

_KINDS = [
    ("Impossible travel sign-in", "high", "identity", "dk-travel"),
    ("Impossible travel sign-in", "high", "identity", "dk-travel"),
    ("Impossible travel sign-in", "high", "identity", "dk-travel"),
    ("Encoded PowerShell on finance laptop", "critical", "endpoint", "dk-ps"),
    ("Port scan from guest wifi", "low", "network", "dk-scan"),
    ("Port scan from guest wifi", "low", "network", "dk-scan"),
    ("Port scan from guest wifi", "low", "network", "dk-scan"),
    ("Port scan from guest wifi", "low", "network", "dk-scan"),
    ("New admin role granted", "medium", "cloud", "dk-admin"),
    ("Mass file download", "high", "cloud", "dk-dl"),
]


def seed_alerts() -> dict[str, dict]:
    out: dict[str, dict] = {}
    n = 100
    for tenant in TENANTS:
        for title, sev, src, dk in _KINDS:
            n += 1
            out[f"AL-{n}"] = {"id": f"AL-{n}", "tenant": tenant, "title": title, "severity": sev, "source": src,
                              "status": "open", "dedup_key": f"{tenant}:{dk}", "created": f"2026-12-1{n % 9}T0{n % 9}:15:00Z"}
    return out


NOTES = [
    ("N1", "Harbor Bank", "Our analysts close the same port scan alert by hand forty times a morning. We need one click for the whole group."),
    ("N2", "Harbor Bank", "Can we get the evidence for a case as a file we can attach to the audit ticket?"),
    ("N3", "Lumen Health", "Duplicate alerts bury the real ones. Please collapse repeats and let us close them together."),
    ("N4", "Lumen Health", "Searching alerts from last week takes ages and times out."),
    ("N5", "Northline Retail", "We want to pull alerts into our own ticket system through an API with a token we control."),
    ("N6", "Northline Retail", "Closing repeated scans one by one is the worst part of the shift."),
    ("N7", "Harbor Bank", "Export the case timeline to PDF for the regulator, please."),
    ("N8", "Northline Retail", "Love the new layout, thanks."),
]

THEMES = {
    "duplicate-noise": "Repeated alerts have to be closed one at a time",
    "evidence-export": "Cases cannot be exported as evidence",
    "slow-search": "Searching older alerts is slow",
    "api-access": "No customer-controlled API access",
    "other": "Not a request",
}

KEYWORDS = {
    "duplicate-noise": ("same", "duplicate", "repeat", "one by one", "together", "collapse"),
    "evidence-export": ("export", "evidence", "pdf", "attach"),
    "slow-search": ("search", "slow", "times out", "ages"),
    "api-access": ("api", "token", "ticket system"),
}

SEVERITY_WEIGHT = {"duplicate-noise": 3, "evidence-export": 2, "slow-search": 2, "api-access": 1, "other": 0}

BRIEFS = {
    "duplicate-noise": {
        "endpoint": "POST /api/v1/alerts/bulk-close",
        "criteria": ["Closes only open alerts that share the dedup key, for the caller's tenant",
                     "Same Idempotency-Key returns the first result unchanged", "Another tenant's alerts are never touched or revealed",
                     "Returns the ids closed and the ids skipped"],
        "screen": "A group header on the alert list with one Close group button.",
    },
    "evidence-export": {
        "endpoint": "GET /api/v1/cases/{id}/export",
        "criteria": ["Returns the timeline and evidence ids for one case", "404 for a case that belongs to another tenant"],
        "screen": "An Export button on the case page.",
    },
    "slow-search": {
        "endpoint": "GET /api/v1/alerts?q=",
        "criteria": ["Cursor pagination, never an unbounded list", "Index on tenant and created date"],
        "screen": "A search box with a date range.",
    },
    "api-access": {
        "endpoint": "POST /api/v1/tokens",
        "criteria": ["Token is scoped to one tenant and can be revoked", "Shown once, stored hashed"],
        "screen": "A tokens page under settings.",
    },
}

CONSUMERS = {
    "analyst web app": {"Alert": ["id", "title", "severity", "status", "created"], "BulkCloseRequest": ["dedup_key", "reason"]},
    "customer ticket sync": {"Alert": ["id", "severity", "status"], "CaseRequest": ["alert_id", "title"]},
    "nightly report job": {"Alert": ["id", "severity", "source", "created"]},
}

CHANGES = [
    {"id": "c1", "title": "Add an optional assignee to Alert", "model": "Alert", "op": "add_optional", "field": "assignee", "type": "string"},
    {"id": "c2", "title": "Rename Alert.severity to Alert.sev", "model": "Alert", "op": "rename", "field": "severity", "to": "sev"},
    {"id": "c3", "title": "Require an approver when closing a group", "model": "BulkCloseRequest", "op": "add_required", "field": "approver",
     "type": "string"},
    {"id": "c4", "title": "Send Alert.created as a number instead of text", "model": "Alert", "op": "retype", "field": "created", "type": "integer"},
]

REVIEWS = [
    {"id": "d1", "title": "Add a search endpoint", "diff": """+++ b/src/api/alerts.py
+@router.get("/alerts/search", response_model=list[Alert])
+def search(q: str, tenant: str = Depends(tenant_of)):
+    return [a for a in store.alerts.values() if a.tenant == tenant and q in a.title]
+++ b/tests/test_search.py
+def test_search_is_tenant_scoped(client):
+    assert client.get('/alerts/search?q=scan', headers=H_OTHER).json() == []
"""},
    {"id": "d2", "title": "Add an export endpoint", "diff": """+++ b/src/api/cases.py
+@router.get("/cases/{case_id}/export", response_model=CaseExport)
+def export(case_id: str, tenant: str = Depends(tenant_of)):
+    return build_export(store.cases[case_id])
"""},
    {"id": "d3", "title": "Add a token endpoint", "diff": """+++ b/src/api/tokens.py
+@router.post("/tokens")
+def create(tenant: str):
+    return mint(store.tokens, tenant)
+++ b/tests/test_tokens.py
+def test_mint(client):
+    assert client.post('/tokens').status_code == 200
"""},
]
