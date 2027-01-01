"""The made-up system: five services, who calls whom, what each one promises and who owns it."""

# target: share of requests that must be good over 30 days; limit_ms: slower than this is not good.
# wait_ms: how long a caller waits before it gives up.
SERVICES = {
    "sign-in": {"title": "sign-in", "owner": "Identity team", "target": 0.999, "limit_ms": 1000, "wait_ms": 3000,
                "own_ms": 60, "error": 0.0002, "noun": "sign-in requests",
                "tried_days": 12, "on_duty": True},
    "portal": {"title": "client portal", "owner": "Advisor web team", "target": 0.995, "limit_ms": 2000,
               "wait_ms": None, "own_ms": 200, "error": 0.0005, "noun": "portal pages",
               "tried_days": 5, "on_duty": True},
    "balances": {"title": "account balances", "owner": "Accounts data team", "target": 0.995, "limit_ms": 1000,
                 "wait_ms": 4000, "own_ms": 120, "error": 0.0005, "noun": "balance requests",
                 "tried_days": 45, "on_duty": True},
    "orders": {"title": "trading orders", "owner": "Order routing team", "target": 0.999, "limit_ms": 2000,
               "wait_ms": 3000, "own_ms": 150, "error": 0.0002, "noun": "order requests",
               "tried_days": None, "on_duty": False},
    "documents": {"title": "documents", "owner": "Records team", "target": 0.99, "limit_ms": 3000,
                  "wait_ms": 4000, "own_ms": 300, "error": 0.001, "noun": "document requests",
                  "tried_days": None, "on_duty": True},
}

# caller -> [(called service, share of the caller's requests that make the call)], in call order.
CALLS = {
    "portal": [("sign-in", 1.0), ("balances", 0.85), ("documents", 0.35)],
    "balances": [("orders", 0.6)],
}

ENTRY = "portal"

# A request with this status or higher failed. 499 is "the caller gave up waiting".
FAILED = 499


def is_bad(service: str, status: int, ms: int) -> bool:
    return status >= FAILED or ms > SERVICES[service]["limit_ms"]
