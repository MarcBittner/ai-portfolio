"""Synthetic services and a queue of changes waiting to ship."""

SERVICES = {
    "returns-api": {"stack": "PHP / Laravel", "owner": "returns team", "replicas": 12, "does": "customers start returns and exchanges"},
    "refund-worker": {"stack": "Laravel queue worker", "owner": "payments team", "replicas": 6, "does": "issues refunds and store credit"},
    "tracking-webhooks": {"stack": "Go", "owner": "orders team", "replicas": 8, "does": "receives carrier tracking events"},
    "fraud-score": {"stack": "Python", "owner": "risk team", "replicas": 4, "does": "scores a return for abuse"},
}

_SAFE = {"tests": True, "migration": None, "probes": True, "limits": True, "secret_in_env": False, "retry_safe": True, "permissions": []}


def _change(cid, title, service, author, behaviour="healthy", **facts):
    return {"id": cid, "title": title, "service": service, "author": author, "behaviour": behaviour, "facts": {**_SAFE, **facts}}


CHANGES = {c["id"]: c for c in [
    _change("C-101", "Show the exchange option first on the return screen", "returns-api", "engineer"),
    _change("C-102", "Rename orders.rma_code to orders.return_code", "returns-api", "engineer", migration="rename_column"),
    _change("C-103", "Offer bonus store credit when a customer picks credit over refund", "returns-api", "agent", behaviour="errors"),
    _change("C-104", "Cache carrier lookups in memory", "tracking-webhooks", "engineer", behaviour="leak"),
    _change("C-105", "Retry failed refunds automatically", "refund-worker", "agent", retry_safe=False, permissions=["payments: issue refunds"]),
    _change("C-106", "Let the fraud scorer read order history", "fraud-score", "agent", permissions=["database: read orders (customer data)"]),
    _change("C-107", "Upgrade the HTTP client library", "tracking-webhooks", "agent", behaviour="carrier_outage"),
]}

LOGS = {
    "errors": [
        "returns-api canary  TypeError: StoreCredit::bonus(): Argument #2 ($rate) must be of type float, null given",
        "returns-api canary  at app/Services/StoreCredit.php:41 merchant has no bonus rate configured",
        "returns-api canary  POST /returns/{id}/resolve 500",
    ],
    "leak": [
        "tracking-webhooks canary  Last State: Terminated  Reason: OOMKilled  Exit Code: 137",
        "tracking-webhooks canary  carrier_cache entries keep growing, no eviction",
        "tracking-webhooks canary  Back-off restarting failed container",
    ],
    "carrier_outage": [
        "tracking-webhooks canary  upstream carrier API 503 Service Unavailable",
        "tracking-webhooks stable  upstream carrier API 503 Service Unavailable",
        "tracking-webhooks stable  retry budget exhausted for carrier API",
    ],
}
