"""Made-up estate: services, owners, dependencies, runbooks, past incidents and recent changes."""

TEAMS = {
    "web": "Web", "payments": "Payments", "identity": "Identity", "data": "Data platform",
    "platform": "Platform", "network": "Network", "search": "Search", "messaging": "Messaging",
}

# service: (owning team, services it calls)
SERVICES = {
    "storefront": ("web", ["checkout-api", "search-api", "login"]),
    "checkout-api": ("payments", ["payment-gateway", "orders-db", "login"]),
    "payment-gateway": ("payments", ["edge-proxy"]),
    "login": ("identity", ["sessions-cache"]),
    "sessions-cache": ("platform", []),
    "orders-db": ("data", ["storage-volume"]),
    "storage-volume": ("platform", []),
    "search-api": ("search", ["search-index"]),
    "search-index": ("search", ["storage-volume"]),
    "edge-proxy": ("network", []),
    "email-worker": ("messaging", ["job-queue"]),
    "job-queue": ("messaging", ["sessions-cache"]),
}

RUNBOOKS = {
    "RB-01": ("payment-gateway", "Card provider calls time out", "timeout upstream card provider declined latency 504 payment", "fail over to the second card provider"),
    "RB-02": ("checkout-api", "Errors after a checkout release", "5xx error rate exception deploy release checkout", "roll back the last checkout release"),
    "RB-03": ("orders-db", "Connection pool exhausted", "connection pool exhausted too many connections slow query lock orders", "stop the longest running query"),
    "RB-04": ("storage-volume", "Volume nearly full or slow", "disk full volume iops latency write stalled space", "grow the volume by 20 percent"),
    "RB-05": ("login", "Sign-ins failing", "sign-in failure 401 token expired certificate login", "restart the token service"),
    "RB-06": ("sessions-cache", "Cache memory pressure", "evictions memory cache hit rate out of memory sessions", "add one cache node"),
    "RB-07": ("edge-proxy", "TLS or DNS trouble at the edge", "tls certificate handshake dns resolve connection refused 502 edge", "switch to the standby edge pool"),
    "RB-08": ("search-index", "Index falling behind", "index lag stale results reindex shard search", "restart the indexer"),
    "RB-09": ("job-queue", "Jobs backing up", "queue depth backlog consumer lag jobs delayed", "add two consumers"),
    "RB-10": ("email-worker", "Mail not leaving", "email bounce smtp send failure mail delayed", "pause sending and drain the queue"),
}

# (id, service at fault, what was seen)
PAST = [
    ("INC-204", "orders-db", "checkout errors, connection pool exhausted on the orders database after a long report query"),
    ("INC-219", "storage-volume", "orders writes stalled, volume latency high, search indexing also slow"),
    ("INC-231", "payment-gateway", "checkout 504 timeouts calling the card provider, payment latency"),
    ("INC-247", "sessions-cache", "sign-in slow and jobs delayed, cache evictions and memory pressure"),
    ("INC-252", "edge-proxy", "payment calls refused, TLS handshake errors at the edge"),
    ("INC-266", "checkout-api", "5xx error rate jumped minutes after a checkout release"),
    ("INC-270", "login", "sign-in failures, expired token certificate"),
    ("INC-283", "search-index", "stale search results, index lag on one shard"),
    ("INC-291", "job-queue", "queue depth climbing, consumer lag, confirmation mail late"),
    ("INC-305", "email-worker", "smtp send failures, bounces from the mail relay"),
    ("INC-318", "storage-volume", "disk full on the volume, database writes failing"),
    ("INC-322", "sessions-cache", "sessions dropped, cache out of memory"),
]

# (id, service, minutes before the first alert, what changed)
CHANGES = [
    ("CHG-88", "checkout-api", 9, "release 4.12 of checkout"),
    ("CHG-91", "search-api", 240, "search ranking flag turned on"),
]

SCENARIOS = {
    "storage": {
        "label": "Checkout broken, storage underneath",
        "alerts": "storefront: checkout page 5xx error rate 12%\ncheckout-api: p99 latency 9s, writes to orders timing out\norders-db: slow query, write stalled\nstorage-volume: volume write latency 400ms, iops at limit\nsearch-index: index lag 14 minutes",
    },
    "release": {
        "label": "Errors right after a release",
        "alerts": "storefront: checkout page 5xx error rate 8%\ncheckout-api: 5xx error rate 22% with exception after deploy",
    },
    "edge": {
        "label": "Card payments failing",
        "alerts": "checkout-api: payment calls failing 502\npayment-gateway: upstream connection refused\nedge-proxy: tls handshake errors rising",
    },
    "unclear": {
        "label": "Not enough to go on",
        "alerts": "storefront: customers report pages are slow",
    },
}
