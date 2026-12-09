"""Synthetic fleet: every cluster, team and number here is made up."""

TIERS = ["dev", "staging", "prod", "tier0"]

# name, cloud, team, tier, minor version, static keys, removed APIs, has network policy, monthly USD, drift
_ROWS = [
    ("ingest-dev", "aws", "ingest", "dev", 32, 0, 0, True, 2100, ()),
    ("query-dev", "gcp", "query", "dev", 32, 0, 1, True, 1800, ()),
    ("alerts-dev", "azure", "alerting", "dev", 32, 0, 0, False, 1500, ()),
    ("billing-dev", "aws", "billing", "dev", 31, 1, 0, True, 900, ("node pool size",)),
    ("ingest-stg", "aws", "ingest", "staging", 32, 0, 0, True, 6400, ()),
    ("query-stg", "gcp", "query", "staging", 32, 0, 0, True, 5900, ()),
    ("alerts-stg", "azure", "alerting", "staging", 32, 0, 0, True, 3800, ("public endpoint on",)),
    ("web-stg", "gcp", "web", "staging", 32, 0, 0, False, 2700, ()),
    ("ingest-prod-us", "aws", "ingest", "prod", 32, 0, 0, True, 41000, ()),
    ("query-prod-us", "gcp", "query", "prod", 32, 0, 0, True, 38500, ("node pool size",)),
    ("query-prod-eu", "gcp", "query", "prod", 32, 0, 2, True, 29700, ()),
    ("alerts-prod", "azure", "alerting", "prod", 32, 0, 0, True, 17200, ()),
    ("web-prod", "gcp", "web", "prod", 32, 0, 0, True, 9800, ()),
    ("billing-prod", "aws", "billing", "prod", 31, 3, 0, True, 7600, ("workload identity off", "node pool size")),
    ("ingest-core", "aws", "ingest", "tier0", 32, 0, 0, True, 63000, ()),
    ("auth-core", "azure", "identity", "tier0", 32, 0, 0, True, 12400, ()),
]
_KEYS = ("name", "cloud", "team", "tier", "version", "static_keys", "removed_apis", "netpol", "monthly_usd", "drift")
CLUSTERS = [dict(zip(_KEYS, r, strict=True)) for r in _ROWS]

CHANGES = {
    "workload-identity": {
        "title": "Replace static cloud keys with workload identity",
        "blocker": lambda c: f"{c['static_keys']} workload(s) still use a static cloud key" if c["static_keys"] else "",
        # canary telemetry the gate reads: cluster -> error ratio after apply
        "bad": {"query-stg": 0.064},
        "why": "token exchange fails for a sidecar pinned to an old SDK",
    },
    "k8s-upgrade": {
        "title": "Upgrade every cluster to Kubernetes 1.33",
        "blocker": lambda c: f"{c['removed_apis']} object(s) use an API removed in 1.33" if c["removed_apis"] else (
            "two minor versions behind; step to 1.32 first" if c["version"] < 32 else ""),
        "bad": {},
        "why": "",
    },
    "default-deny": {
        "title": "Default-deny network policy in every namespace",
        "blocker": lambda c: "" if c["netpol"] else "no allow rules written; default-deny would cut all traffic",
        "bad": {"ingest-prod-us": 0.031},
        "why": "egress to the metrics gateway was not in the allow list",
    },
}

REPLIES = {
    "workload-identity": [
        ("ingest", "We tried this on a branch last sprint. Fine by us, go whenever."),
        ("query", "Please not before the 18th, we are in a change freeze for the quarter-end load test."),
        ("alerting", "We have no idea how to map our service account to the new role. Can someone pair with us?"),
        ("billing", "All set on our side, ship it."),
        ("web", "I do not think we should do this at all until the local dev story is solved."),
        ("identity", "Noted. Will circle back."),
    ],
    "k8s-upgrade": [
        ("ingest", "Happy to go in the first wave."),
        ("query", "Our operator chart still emits the old API. We need help rewriting it."),
        ("alerting", "Hold until after the 12th, nothing changes in our clusters during the audit."),
        ("billing", "Looks good, no concerns."),
        ("web", "Sure, go ahead."),
        ("identity", "We disagree with doing core in the same month as the edge. Please reconsider."),
    ],
    "default-deny": [
        ("ingest", "Ship it, our policies are already in place."),
        ("query", "Fine by us."),
        ("alerting", "Not this week please, we have a freeze until the 9th."),
        ("billing", "Can someone help us work out which egress we need?"),
        ("web", "We do not have capacity to write allow rules and we object to a deadline."),
        ("identity", "ok? depends what it touches I guess"),
    ],
}
