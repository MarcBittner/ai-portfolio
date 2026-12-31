"""A made-up trading platform: components, config options and three environments."""

ENVS = ["QA", "Staging", "Production"]

# name: (version in QA, in Staging, in Production)
VERSIONS = {
    "order-gateway": ("7.4.0", "7.3.2", "7.3.2"),
    "pricing-engine": ("5.2.0", "5.1.4", "5.1.4"),
    "risk-service": ("3.7.1", "3.7.1", "3.7.1"),
    "admin-console": ("2.9.0", "2.9.0", "2.8.5"),
}

# component: {version: {other component: minimum version}}
NEEDS = {
    "pricing-engine": {"5.2.0": {"risk-service": "3.8.0"}},
    "order-gateway": {"7.4.0": {"pricing-engine": "5.2.0"}},
}

AVAILABLE = {"risk-service": ["3.7.1", "3.8.0"]}


def option(component, key, kind, impact, values, *, scope="promote", restart=False, low=None, high=None, since=None,
           looser=None):
    return {"component": component, "key": key, "kind": kind, "impact": impact,
            "values": dict(zip(ENVS, values, strict=True)), "scope": scope, "restart": restart,
            "low": low, "high": high, "since": since, "looser": looser}


OPTIONS = [
    option("order-gateway", "venue_endpoint", "text",
           "Where orders are sent. A test address in Production loses trades; a live one in QA sends real orders.",
           ["sim.venue.test:9001", "cert.venue.test:9001", "live.venue.test:9001"], scope="environment", restart=True),
    option("order-gateway", "max_orders_per_second", "int",
           "Throttle towards the venue. Higher raises the damage a runaway strategy can do.",
           [2000, 500, 500], low=1, high=1000, looser="higher"),
    option("order-gateway", "cancel_on_disconnect", "bool",
           "Cancels resting orders when the session drops. Off leaves orders in the market unattended.",
           [True, True, True], restart=True, looser="false"),
    option("pricing-engine", "quote_stale_ms", "int",
           "Age at which a price is no longer used. Higher means quoting on older market data.",
           [250, 100, 100], low=10, high=500, looser="higher"),
    option("pricing-engine", "cpu_pinning", "text",
           "Cores reserved for the hot path. It depends on the host, so it never travels with a release.",
           ["0-1", "2-5", "2-9"], scope="environment", restart=True),
    option("pricing-engine", "book_depth", "int",
           "Price levels kept per instrument. New in 5.2: more depth costs latency.",
           [10, None, None], low=1, high=20, restart=True, since="5.2.0"),
    option("risk-service", "max_order_notional", "int",
           "Largest single order allowed, in dollars. Raising it loosens a pre-trade risk limit.",
           [5_000_000, 1_000_000, 1_000_000], low=1000, high=2_000_000, looser="higher"),
    option("risk-service", "db_host", "text",
           "MariaDB that records positions. A wrong host mixes test and real positions.",
           ["db.qa.internal", "db.stg.internal", "db.prod.internal"], scope="environment", restart=True),
    option("admin-console", "session_timeout_min", "int",
           "Minutes before an idle operator is signed out.", [30, 30, 15], low=5, high=60, looser="higher"),
]
