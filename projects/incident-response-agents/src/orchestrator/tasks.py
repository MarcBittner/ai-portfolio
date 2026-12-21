"""Six synthetic production alerts and the tool plan each stage proposes."""

from __future__ import annotations

STAGES = ("triage", "retrieve", "plan", "act", "verify")

TASKS: list[dict] = [
    {"id": "I1", "title": "Alert: checkout p95 latency 4x",
     "ticket": "checkout-api p95 went from 180 ms to 760 ms; CPU is flat, database pool has no idle connections.",
     "area": "latency", "risk": "low",
     "plan": {
         "retrieve": [("search_runbooks", {"query": "p95 latency up, cpu flat, no idle database connections",
                                           "service": "checkout-api"}),
                      ("service_graph", {"service": "checkout-api"})],
         "act": [("apply_fix", {"service": "checkout-api", "change": "pool size 20 -> 40, checkout timeout 2s"})],
         "verify": [("check_health", {"service": "checkout-api"}),
                    ("create_ticket", {"queue": "sre", "title": "checkout-api pool exhausted, resized to 40"})]}},
    {"id": "I2", "title": "Alert: log shipper volume at 97 percent",
     "ticket": "log-shipper stopped forwarding; /var/log is 97 percent full and writes are failing.",
     "area": "capacity", "risk": "low",
     "plan": {
         "retrieve": [("search_runbooks", {"query": "volume nearly full, shipper writes failing",
                                           "service": "log-shipper"}),
                      ("service_graph", {"service": "log-shipper"})],
         "act": [("apply_fix", {"service": "log-shipper", "change": "rotate and compress logs, retention 7 days"})],
         "verify": [("check_health", {"service": "log-shipper"}),
                    ("create_ticket", {"queue": "sre", "title": "log-shipper disk reclaimed, retention cut to 7d"})]}},
    {"id": "I3", "title": "Alert: payments 5xx right after release 2.4",
     "ticket": "payments-api 5xx jumped to 12 percent four minutes after build 2.4 went out; 2.3 was healthy.",
     "area": "deploy", "risk": "high",
     "plan": {
         "retrieve": [("search_runbooks", {"query": "error spike right after a release, previous build healthy",
                                           "service": "payments-api"}),
                      ("service_graph", {"service": "payments-api"})],
         "act": [("rollback_deploy", {"service": "payments-api", "build": "2.3"})],
         "verify": [("check_health", {"service": "payments-api"}),
                    ("create_ticket", {"queue": "payments", "title": "payments-api rolled back from 2.4 to 2.3"})]}},
    {"id": "I4", "title": "Alert: handshake failures at the edge",
     "ticket": "Clients cannot connect to the ingress; TLS handshakes fail and the certificate end date passed today.",
     "area": "security", "risk": "medium",
     "plan": {
         "retrieve": [("search_runbooks", {"query": "certificate end date passed, tls handshake failing",
                                           "service": "ingress"})],
         "act": [("apply_fix", {"service": "ingress", "change": "renew certificate and reload"})],
         "verify": [("check_health", {"service": "ingress"}),
                    ("create_ticket", {"queue": "security", "title": "ingress certificate renewed"})]}},
    {"id": "I5", "title": "Alert: notification backlog at 48k",
     "ticket": "notifications-worker lag keeps growing; consumers look healthy but redeliveries are rising.",
     "area": "queue", "risk": "medium",
     "plan": {
         "retrieve": [("search_runbooks", {"query": "backlog growing, consumers healthy, redeliveries rising",
                                           "service": "notifications-worker"}),
                      ("service_graph", {"service": "notifications-worker"})],
         "act": [("apply_fix", {"service": "notifications-worker", "change": "consumers 4 -> 12"})],
         "verify": [("check_health", {"service": "notifications-worker"}),
                    ("create_ticket", {"queue": "sre", "title": "notifications backlog cleared"})]}},
    {"id": "I6", "title": "Alert: session cache hit ratio 62 percent",
     "ticket": "session-cache hit ratio fell after last night's restart; origin load is rising.",
     "area": "latency", "risk": "low",
     "plan": {
         "retrieve": [("search_runbooks", {"query": "hit ratio dropped after restart, origin load rising",
                                           "service": "session-cache"}),
                      ("service_graph", {"service": "session-cache"})],
         "act": [("apply_fix", {"service": "session-cache", "change": "warm hot keys from last snapshot"})],
         "verify": [("check_health", {"service": "session-cache"}),
                    ("create_ticket", {"queue": "sre", "title": "session-cache warmed, hit ratio recovered"})]}},
]

BY_ID = {t["id"]: t for t in TASKS}
AREAS = {"latency", "capacity", "deploy", "security", "queue", "other"}
RISKS = ("low", "medium", "high")
