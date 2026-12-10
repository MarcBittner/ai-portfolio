"""Everything that decides something lives here, with no model involved."""
from pageline.scenarios import INTERVAL, REGIONS, Scenario, onset

CONFIRM_FAILS = 2
CONFIRM_REGIONS = 2
PROOF = 4
DEPLOY_WINDOW = 600

CAUSES = {
    "bad_deploy": ("A release broke the service", "Roll back the release"),
    "dependency": ("An outside provider is failing", "Do not roll back. Queue orders and watch the provider"),
    "certificate": ("A TLS certificate expired", "Renew the certificate and fix the renewal job"),
    "unknown": ("Not proven", "Page a person with what was ruled out"),
}


def longest_run(ticks) -> int:
    best = run = 0
    prev = None
    for t in sorted(ticks):
        run = run + 1 if prev is not None and t == prev + 1 else 1
        best, prev = max(best, run), t
    return best


def confirm(failures: dict) -> dict:
    confirmed = [r for r in REGIONS if longest_run(failures.get(r, ())) >= CONFIRM_FAILS]
    declared = len(confirmed) >= CONFIRM_REGIONS
    at = None
    if declared:
        firsts = []
        for r in confirmed:
            t = sorted(failures[r])
            firsts.append(next(b for a, b in zip(t, t[1:], strict=False) if b == a + 1))
        at = sorted(firsts)[CONFIRM_REGIONS - 1] * INTERVAL
    status = "operational" if not declared else "outage" if len(confirmed) == len(REGIONS) else "degraded"
    return {"declared": declared, "regions": confirmed, "declared_at": at, "status": status,
            "rule": f"{CONFIRM_FAILS} failures in a row in at least {CONFIRM_REGIONS} regions"}


def root_cause(sc: Scenario) -> dict:
    start = onset(sc.failures)
    points = {c: [] for c in ("bad_deploy", "dependency", "certificate")}
    deploys = [e for e in sc.evidence if e.kind == "deploy" and e.facts["service"] == sc.service
               and 0 <= start - e.facts["at"] <= DEPLOY_WINDOW]
    for e in deploys:
        points["bad_deploy"].append((2, e.id, "this service was released shortly before the first failure"))
    for e in sc.evidence:
        f = e.facts
        if e.kind == "log" and f.get("first_seen") is not None and any(f["first_seen"] >= d.facts["at"] for d in deploys):
            points["bad_deploy"].append((2, e.id, "a new error appeared after the release"))
        if e.kind == "trace" and f.get("outbound_timeout"):
            points["dependency"].append((2, e.id, "requests stall on an outbound call"))
        if e.kind == "provider" and f.get("degraded"):
            points["dependency"].append((2, e.id, "the provider itself reports trouble"))
        if e.kind == "check" and f.get("tls_error"):
            points["certificate"].append((2, e.id, "the browser rejects the certificate"))
        if e.kind == "cert" and f.get("expired_at", start + 1) <= start:
            points["certificate"].append((2, e.id, "the certificate expired just before the first failure"))
    scores = {c: sum(p for p, _, _ in v) for c, v in points.items()}
    best = max(scores, key=scores.get)
    cause = best if scores[best] >= PROOF else "unknown"
    title, action = CAUSES[cause]
    return {
        "cause": cause, "title": title, "action": action, "proof_needed": PROOF,
        "scores": [{"cause": c, "title": CAUSES[c][0], "score": s,
                    "reasons": [{"evidence": e, "why": w} for _, e, w in points[c]]} for c, s in scores.items()],
        "cites": [e for _, e, _ in points.get(cause, [])],
    }


def paging(inc: dict) -> list[dict]:
    if not inc["declared"]:
        return [{"at": None, "who": "Nobody", "what": "logged for the morning; one region is not an incident"}]
    t = inc["declared_at"]
    return [
        {"at": t, "who": "Primary on-call", "what": "phone call and push"},
        {"at": t + 300, "who": "Secondary on-call", "what": "if not acknowledged in 5 minutes"},
        {"at": t + 900, "who": "Engineering lead", "what": "if still open and unacknowledged"},
    ]


def template_update(sc: Scenario, inc: dict) -> str:
    scope = "all regions" if inc["status"] == "outage" else "some regions"
    return (f"We are investigating a problem with {sc.feature} affecting customers in {scope}. "
            "Our on-call engineer has been alerted. We will post another update as we learn more.")
