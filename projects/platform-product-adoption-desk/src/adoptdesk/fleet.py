"""Synthetic fleet: every cluster, team and number here is made up."""

TIERS = ["dev", "staging", "prod", "tier0"]

# name, cloud, team, tier, minor version, static keys, removed APIs, has network policy, monthly USD, drift
_ROWS = [
    ("orders-dev", "aws", "orders", "dev", 32, 0, 0, True, 2100, ()),
    ("warehouse-dev", "gcp", "warehouse", "dev", 32, 0, 1, True, 1800, ()),
    ("transport-dev", "azure", "transport", "dev", 32, 0, 0, False, 1500, ()),
    ("commerce-dev", "aws", "commerce", "dev", 31, 1, 0, True, 900, ("node pool size",)),
    ("orders-stg", "aws", "orders", "staging", 32, 0, 0, True, 6400, ()),
    ("warehouse-stg", "gcp", "warehouse", "staging", 32, 0, 0, True, 5900, ()),
    ("transport-stg", "azure", "transport", "staging", 32, 0, 0, True, 3800, ("public endpoint on",)),
    ("checkout-stg", "gcp", "checkout", "staging", 32, 0, 0, False, 2700, ()),
    ("orders-prod-us", "aws", "orders", "prod", 32, 0, 0, True, 41000, ()),
    ("warehouse-prod-us", "gcp", "warehouse", "prod", 32, 0, 0, True, 38500, ("node pool size",)),
    ("warehouse-prod-eu", "gcp", "warehouse", "prod", 32, 0, 2, True, 29700, ()),
    ("transport-prod", "azure", "transport", "prod", 32, 0, 0, True, 17200, ()),
    ("checkout-prod", "gcp", "checkout", "prod", 32, 0, 0, True, 9800, ()),
    ("commerce-prod", "aws", "commerce", "prod", 31, 3, 0, True, 7600, ("workload identity off", "node pool size")),
    ("orders-core", "aws", "orders", "tier0", 32, 0, 0, True, 63000, ()),
    ("ai-core", "azure", "ai", "tier0", 32, 0, 0, True, 12400, ()),
]
_KEYS = ("name", "cloud", "team", "tier", "version", "static_keys", "removed_apis", "netpol", "monthly_usd", "drift")
CLUSTERS = [dict(zip(_KEYS, r, strict=True)) for r in _ROWS]

CHANGES = {
    "workload-identity": {
        "title": "Replace static cloud keys with workload identity",
        "blocker": lambda c: f"{c['static_keys']} workload(s) still use a static cloud key" if c["static_keys"] else "",
        # canary telemetry the gate reads: cluster -> error ratio after apply
        "bad": {"warehouse-stg": 0.064},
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
        "bad": {"orders-prod-us": 0.031},
        "why": "egress to the metrics gateway was not in the allow list",
    },
}

REPLIES = {
    "workload-identity": [
        ("orders", "We tried this on a branch last sprint. Fine by us, go whenever."),
        ("warehouse", "Please not before the 18th, we are in a change freeze for the quarter-end load test."),
        ("transport", "We have no idea how to map our service account to the new role. Can someone pair with us?"),
        ("commerce", "All set on our side, ship it."),
        ("checkout", "I do not think we should do this at all until the local dev story is solved."),
        ("ai", "Noted. Will circle back."),
    ],
    "k8s-upgrade": [
        ("orders", "Happy to go in the first wave."),
        ("warehouse", "Our operator chart still emits the old API. We need help rewriting it."),
        ("transport", "Hold until after the 12th, nothing changes in our clusters during the audit."),
        ("commerce", "Looks good, no concerns."),
        ("checkout", "Sure, go ahead."),
        ("ai", "We disagree with doing core in the same month as the edge. Please reconsider."),
    ],
    "default-deny": [
        ("orders", "Ship it, our policies are already in place."),
        ("warehouse", "Fine by us."),
        ("transport", "Not this week please, we have a freeze until the 9th."),
        ("commerce", "Can someone help us work out which egress we need?"),
        ("checkout", "We do not have capacity to write allow rules and we object to a deadline."),
        ("ai", "ok? depends what it touches I guess"),
    ],
}
