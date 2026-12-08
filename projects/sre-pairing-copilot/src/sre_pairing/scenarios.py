"""Synthetic multi-tenant platform telemetry: per-minute metrics, sampled error logs and change events for five scenarios."""

import random
from functools import cache

START = 13 * 60 + 30
MINUTES = 90
TENANTS_TOTAL = 5000

SERVICES = {
    "edge-alb": {"rpm": 42000, "slo": 0.999, "what": "load balancer in front of everything"},
    "dealer-api": {"rpm": 21000, "slo": 0.999, "what": "ECS service, REST and SOAP"},
    "tenant-config": {"rpm": 12000, "slo": 0.9995, "what": "DynamoDB per-tenant configuration"},
    "inventory-sync": {"rpm": 6000, "slo": 0.995, "what": "EventBridge to Lambda event path"},
    "web-lamp": {"rpm": 9000, "slo": 0.999, "what": "LAMP storefront on Nginx and PHP"},
}
UPSTREAM = {"edge-alb": ["dealer-api", "web-lamp"], "dealer-api": ["tenant-config"]}

SCENARIOS = {
    "bad-deploy": {
        "title": "Errors right after a release", "service": "dealer-api", "onset": 33, "end": 53, "rate": 0.18, "spread": {"edge-alb": 0.07},
        "code": "NullPointerException", "msg": "tenant feed config has no sunsetDate", "tenants": 212, "skew": 0.0, "prior_spent": 0.72,
        "events": [(32, "deploy", "dealer-api", "deploy dealer-api v2026.12.08-3 (pipeline run 8841)"), (37, "alarm", "dealer-api", "alarm dealer-api-5xx-burn fired"),
                   (51, "deploy", "dealer-api", "rollback dealer-api to v2026.12.08-2")],
        "truth": {"incident": True, "category": "change", "first_service": "dealer-api"},
    },
    "hot-tenant": {
        "title": "One dealer group floods the config table", "service": "tenant-config", "onset": 40, "end": 62, "rate": 0.09, "spread": {"dealer-api": 0.03, "edge-alb": 0.012},
        "code": "ProvisionedThroughputExceededException", "msg": "write rate exceeded for table tenant-config", "tenants": 40, "skew": 0.74, "prior_spent": 0.3,
        "events": [(41, "alarm", "tenant-config", "alarm tenant-config-throttles fired"), (58, "scale", "tenant-config", "autoscaling raised write capacity")],
        "truth": {"incident": True, "category": "capacity-hot-tenant", "first_service": "tenant-config"},
    },
    "event-backlog": {
        "title": "Inventory events pile up", "service": "inventory-sync", "onset": 25, "end": 70, "rate": 0.33, "spread": {},
        "code": "TooManyRequestsException", "msg": "Rate Exceeded: concurrent invocations at reserved limit", "tenants": 1200, "skew": 0.0, "prior_spent": 0.2,
        "events": [(27, "alarm", "inventory-sync", "alarm eventbridge-failed-invocations fired"), (68, "scale", "inventory-sync", "reserved concurrency raised by on-call")],
        "truth": {"incident": True, "category": "backpressure", "first_service": "inventory-sync"},
    },
    "cert-expiry": {
        "title": "Storefronts fail the TLS handshake", "service": "web-lamp", "onset": 50, "end": 66, "rate": 0.22, "spread": {"edge-alb": 0.05},
        "code": "CertificateExpired", "msg": "TLS handshake failed: certificate has expired", "tenants": 330, "skew": 0.0, "prior_spent": 0.1,
        "events": [(52, "alarm", "web-lamp", "alarm web-lamp-5xx-burn fired"), (64, "config", "web-lamp", "renewed certificate attached to listener")],
        "truth": {"incident": True, "category": "expiry", "first_service": "web-lamp"},
    },
    "bot-noise": {
        "title": "Loud 404s from a scanner (no customer impact)", "service": "edge-alb", "onset": 30, "end": 60, "rate": 0.0, "spread": {},
        "code": "404 Not Found", "msg": "GET /wp-login.php", "tenants": 3, "skew": 0.0, "prior_spent": 0.2, "client_rate": 0.4,
        "events": [(31, "alarm", "edge-alb", "alarm edge-alb-4xx-high fired")],
        "truth": {"incident": False, "category": "none", "first_service": ""},
    },
}


def clock(m: int) -> str:
    t = START + m
    return f"{t // 60:02d}:{t % 60:02d}"


@cache
def build(sid: str) -> dict:
    sc = SCENARIOS[sid]
    rng = random.Random(sid)
    metrics: dict[str, list[dict]] = {}
    for name, sv in SERVICES.items():
        rows = []
        for m in range(MINUTES):
            req = int(sv["rpm"] * (1 + rng.uniform(-0.04, 0.04)))
            rate = rng.uniform(0.0002, 0.0007)
            if sc["rate"] and sc["onset"] <= m < sc["end"]:
                ramp = min(1.0, (m - sc["onset"] + 1) / 2)
                if name == sc["service"]:
                    rate = sc["rate"] * ramp * rng.uniform(0.9, 1.1)
                elif name in sc["spread"] and m >= sc["onset"] + 1:
                    rate = sc["spread"][name] * ramp * rng.uniform(0.9, 1.1)
            rows.append({"m": m, "req": req, "err": int(req * rate), "p99_ms": int(rng.uniform(120, 160) * (1 + 6 * rate))})
        metrics[name] = rows
    pool = [f"d-{i:04d}" for i in rng.sample(range(1, TENANTS_TOTAL + 1), sc["tenants"])]
    hot = pool[0]
    logs = []
    for m in range(sc["onset"], sc["end"], 1):
        burst = max(1, round(120 / (sc["end"] - sc["onset"]) + rng.uniform(-0.5, 1.5)))
        n = 3 if sc.get("client_rate") else burst
        for _ in range(n):
            t = hot if rng.random() < sc["skew"] else rng.choice(pool)
            logs.append({"m": m, "service": sc["service"], "level": "WARN" if sc.get("client_rate") else "ERROR", "tenant": t, "code": sc["code"], "msg": sc["msg"]})
    for _ in range(18):
        logs.append({"m": rng.randrange(0, MINUTES), "service": rng.choice(list(SERVICES)), "level": "ERROR", "tenant": f"d-{rng.randint(1, TENANTS_TOTAL):04d}",
                     "code": "SocketTimeoutException", "msg": "upstream read timed out (single request)"})
    logs.sort(key=lambda r: r["m"])
    events = [{"m": m, "kind": k, "service": s, "text": t} for m, k, s, t in sc["events"]]
    return {"id": sid, "title": sc["title"], "metrics": metrics, "logs": logs, "events": events, "prior_spent": sc["prior_spent"], "truth": sc["truth"]}


def listing() -> list[dict]:
    return [{"id": k, "title": v["title"]} for k, v in SCENARIOS.items()]
