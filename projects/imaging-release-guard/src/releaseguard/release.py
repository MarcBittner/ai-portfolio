from . import drift

SERVICES = [
    {"id": "order-intake", "name": "Order intake", "does": "A provider places a scan order", "current": "2.14.0", "next": "2.15.0"},
    {"id": "scheduling", "name": "Scheduling", "does": "The patient gets a slot at a centre", "current": "5.3.1", "next": "5.4.0"},
    {"id": "imaging-gateway", "name": "Imaging gateway", "does": "Scans arrive from the centre", "current": "1.9.4", "next": "1.10.0"},
    {"id": "report-delivery", "name": "Report delivery", "does": "The report reaches the provider", "current": "3.7.2", "next": "3.8.0"},
]
BY_ID = {s["id"]: s for s in SERVICES}

SCENARIOS = {
    "clean": "Healthy version",
    "errors": "Version that returns errors under real traffic",
    "latency": "Version that slows down at higher load",
    "stalled": "Version that answers OK but orders stop moving",
}
# share of traffic at which each fault first shows
FIRST_SEEN = {"errors": 25, "latency": 50, "stalled": 25}
STRATEGIES = {"canary": [5, 25, 50, 100], "bluegreen": [0, 100]}

BASE = {"error_pct": 0.4, "p95_ms": 180, "stuck_pct": 0.5}
FAULT = {"errors": {"error_pct": 3.1}, "latency": {"p95_ms": 290}, "stalled": {"stuck_pct": 9.0}}
ORDERS_PER_MINUTE = 12
STEP_MINUTES = 5


def _gate(seen: dict) -> list[dict]:
    return [
        {"name": "Errors", "value": f"{seen['error_pct']}%", "limit": "1.4%", "ok": seen["error_pct"] <= BASE["error_pct"] + 1.0},
        {"name": "p95 latency", "value": f"{seen['p95_ms']} ms", "limit": "225 ms", "ok": seen["p95_ms"] <= BASE["p95_ms"] * 1.25},
        {"name": "Orders stuck", "value": f"{seen['stuck_pct']}%", "limit": "2.0%", "ok": seen["stuck_pct"] <= 2.0},
    ]


def run(service: str, scenario: str, strategy: str, reverted: set[str]) -> dict:
    svc = BY_ID[service]
    blockers = [f for f in drift.check(reverted)["findings"] if f["service"] == service]
    if blockers:
        return {
            "outcome": "blocked",
            "summary": f"Release of {svc['name']} {svc['next']} refused: AWS no longer matches Terraform. {blockers[0]['title']}.",
            "steps": [],
            "orders_on_fault": 0,
        }

    steps, on_fault, weight = [], 0, 0
    for share in STRATEGIES[strategy]:
        faulty = scenario != "clean" and share >= FIRST_SEEN[scenario]
        seen = BASE | (FAULT[scenario] if faulty else {})
        orders = ORDERS_PER_MINUTE * STEP_MINUTES * share // 100
        checks = _gate(seen)
        ok = all(c["ok"] for c in checks)
        on_fault += orders if faulty else 0
        steps.append({"share": share, "orders": orders, "checks": checks, "action": "continue" if ok else "roll back"})
        weight = share
        if not ok:
            break

    failed = [c["name"].lower() for c in steps[-1]["checks"] if not c["ok"]]
    if failed:
        summary = (
            f"Rolled back automatically at {weight}% because of {' and '.join(failed)}. "
            f"{on_fault} orders went through the faulty version; {svc['current']} is serving all traffic again."
        )
        outcome, weight = "rolled_back", 0
    else:
        summary = f"{svc['name']} {svc['next']} promoted to all traffic."
        outcome = "promoted"
    return {
        "outcome": outcome,
        "summary": summary,
        "steps": steps,
        "orders_on_fault": on_fault,
        "terraform_weights": {"address": f'module.service["{service}"].aws_lb_listener_rule.weighted', "blue": 100 - weight, "green": weight},
    }
