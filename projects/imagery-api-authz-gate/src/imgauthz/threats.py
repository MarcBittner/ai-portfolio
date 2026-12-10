"""The threat model. Each entry is a threat plus the requests that prove it is handled:
`must_refuse` fails the build if it succeeds, `must_allow` fails the build if the fix cuts off real users."""

THREATS = {
    "search_scenes": {
        "route": "GET /scenes?area=", "risk": "Catalog search is public on purpose; it must never return file links.",
        "category": "excessive data exposure", "severity": "medium",
        "must_refuse": [],
        "must_allow": [("cho", {"area": "port"})],
        "must_not_contain": ["/signed/", "licensed_to"],
    },
    "download_scene": {
        "route": "GET /scenes/{id}/download", "risk": "A customer downloads imagery another customer paid for.",
        "category": "object-level authorization (OWASP API1)", "severity": "critical",
        "must_refuse": [("cho", {"id": "sc_harbor"})],
        "must_allow": [("ava", {"id": "sc_harbor"})],
    },
    "get_order": {
        "route": "GET /orders/{id}", "risk": "A competitor learns which site a customer is watching.",
        "category": "object-level authorization (OWASP API1)", "severity": "critical",
        "must_refuse": [("cho", {"id": "ord_41"}), ("sam", {"id": "ord_41"})],
        "must_allow": [("ava", {"id": "ord_41"}), ("ops", {"id": "ord_41"})],
    },
    "cancel_order": {
        "route": "POST /orders/{id}/cancel", "risk": "A read-only user or an outsider cancels a collection order.",
        "category": "function-level authorization (OWASP API5)", "severity": "high",
        "must_refuse": [("ben", {"id": "ord_41"}), ("cho", {"id": "ord_41"}), ("ops", {"id": "ord_41"})],
        "must_allow": [("ava", {"id": "ord_41"})],
    },
    "update_delivery": {
        "route": "PATCH /deliveries/{id}", "risk": "Imagery is redirected to an attacker, or the server is pointed at its own cloud metadata service.",
        "category": "SSRF and mass assignment (OWASP API7, API3)", "severity": "critical",
        "must_refuse": [
            ("ava", {"id": "dlv_7", "body": {"url": "http://169.254.169.254/latest/meta-data/"}}),
            ("ava", {"id": "dlv_7", "body": {"url": "https://drop.example.net/in"}}),
            ("ava", {"id": "dlv_7", "body": {"url": "https://storage.atlas-ag.example/v2", "signed": False}}),
            ("cho", {"id": "dlv_7", "body": {"url": "https://storage.borealis.example/in"}}),
            ("ben", {"id": "dlv_7", "body": {"url": "https://storage.atlas-ag.example/v2"}}),
        ],
        "must_allow": [("ava", {"id": "dlv_7", "body": {"url": "https://storage.atlas-ag.example/v2"}})],
    },
}

BULK_THREAT = {
    "route": "POST /scenes/bulk-download", "risk": "One unlicensed id hidden in a list is downloaded with the licensed ones.",
    "category": "object-level authorization (OWASP API1)", "severity": "critical",
    "must_refuse": [("cho", {"ids": ["sc_wheat", "sc_harbor"]})],
    "must_allow": [("ava", {"ids": ["sc_harbor"]})],
}

# For threat modelling a design note before any code exists.
CATALOG = {
    "bola": ("Object-level authorization: check the caller's licence or ownership on every id, including ids inside lists.", ("id", "download", "scene", "order", "fetch", "bulk")),
    "bfla": ("Function-level authorization: decide which roles may call the action, deny the rest.", ("admin", "cancel", "delete", "approve", "role", "support")),
    "ssrf": ("SSRF: allow only registered destinations; never fetch a caller-chosen address from inside the network.", ("url", "webhook", "callback", "bucket", "endpoint", "import")),
    "mass-assignment": ("Mass assignment: list the fields a caller may change and refuse the rest.", ("update", "patch", "settings", "edit")),
    "resource-limits": ("Resource limits: cap list size, area and rate so one caller cannot exhaust the pipeline.", ("bulk", "list", "export", "batch", "tasking", "all")),
    "audit": ("Audit trail: record who did what to which customer's data, so an incident can be reconstructed.", ("share", "support", "internal", "impersonate", "staff")),
}

SAMPLE_DESIGN = ("New feature: a customer can share an order with a partner company. The partner opens it by order id, "
                 "and we POST a notification to a webhook URL the partner types in. Support staff can edit the share settings.")
