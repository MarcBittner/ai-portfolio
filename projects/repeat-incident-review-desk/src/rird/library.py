from datetime import date

AS_OF = date(2026, 11, 20)
TEAMS = ("Verification", "Platform", "Mobile")

FACTORS = {
    "LIMIT": "no limit on calls to an outside vendor",
    "ALERT": "no alert on the customer-visible symptom",
    "CERT": "certificate expiry not watched",
    "CANARY": "release reached everyone without a canary stage",
    "CONFIG": "configuration changed in production without review",
    "RUNBOOK": "runbook missing a step",
    "AGENT": "coding-agent change merged without an independent reviewer",
    "ORDERING": "event ordering not guaranteed",
}


def _i(id, d, sev, team, title, factors, detect, resolve, notified, pm, change=None):
    return {"id": id, "date": date.fromisoformat(d), "sev": sev, "team": team, "title": title, "factors": factors,
            "detect_min": detect, "resolve_min": resolve, "notified": notified,
            "postmortem_on": date.fromisoformat(pm) if pm else None, "change": change}


INCIDENTS = [
    _i("P01", "2026-03-04", 2, "Verification", "Face-match vendor timeouts spiked", ["LIMIT", "ALERT"], 42, 190, True, "2026-03-09"),
    _i("P02", "2026-04-11", 1, "Platform", "Webhook signing certificate expired", ["CERT", "ALERT"], 55, 160, True, "2026-04-15"),
    _i("P03", "2026-05-02", 2, "Verification", "Release doubled verification latency", ["CANARY"], 25, 95, True, "2026-05-06"),
    _i("P04", "2026-05-29", 2, "Platform", "Flag flipped in production without review", ["CONFIG", "RUNBOOK"], 12, 70, True, "2026-06-02"),
    _i("P05", "2026-06-18", 2, "Verification", "Retry storm against document-OCR vendor", ["LIMIT"], 30, 120, True, "2026-06-23"),
    _i("P06", "2026-07-09", 2, "Mobile", "Token refresh failed after a mobile-backend release", ["CANARY", "ALERT"], 64, 140, True, "2026-07-14"),
    _i("P07", "2026-08-01", 3, "Platform", "Queue backlog, runbook missing a step", ["RUNBOOK"], 20, 85, False, "2026-08-05"),
    _i("P08", "2026-08-27", 2, "Verification", "Agent-written migration dropped an index", ["AGENT", "CANARY"], 15, 110, True, "2026-09-01",
       {"author": "agent", "operator": "engineer-1", "reviewers": []}),
    _i("P09", "2026-09-15", 2, "Platform", "Internal mTLS certificate expired", ["CERT"], 35, 90, True, "2026-09-18"),
    _i("N1", "2026-11-12", 2, "Verification", "Retry storm against face-match vendor", ["LIMIT"], 18, 75, True, None),
    _i("N2", "2026-11-14", 1, "Platform", "Partner API certificate expired", ["CERT"], 40, 130, False, None),
    _i("N3", "2026-11-17", 2, "Mobile", "Agent-written change skipped the canary stage", ["AGENT", "CANARY"], 22, 100, True, None,
       {"author": "agent", "operator": "engineer-1", "reviewers": ["engineer-1"]}),
    _i("N4", "2026-11-18", 3, "Platform", "Webhook events delivered out of order", ["ORDERING"], 90, 210, True, "2026-11-20"),
]
NEW_IDS = ("N1", "N2", "N3", "N4")


def _a(id, inc, factor, team, text, due, closed=None, verified=None, check=""):
    d = date.fromisoformat
    return {"id": id, "incident": inc, "factor": factor, "team": team, "text": text, "due": d(due),
            "closed_on": d(closed) if closed else None, "verified_on": d(verified) if verified else None, "check": check}


ACTIONS = [
    _a("A01", "P01", "LIMIT", "Verification", "Add a per-vendor concurrency limit to the face-match client", "2026-04-15"),
    _a("A02", "P01", "ALERT", "Verification", "Alert on p95 vendor latency", "2026-04-10", "2026-04-08", "2026-04-10", "synthetic slowdown pages on-call in staging"),
    _a("A03", "P02", "CERT", "Platform", "Inventory external certificates and alert 30 days before expiry", "2026-05-20", "2026-05-18", "2026-06-01", "expiry probe fires in staging"),
    _a("A03b", "P02", "ALERT", "Platform", "Alert on failed webhook deliveries per partner", "2026-05-10", "2026-05-09", "2026-05-15", "failed delivery pages within 5 minutes in staging"),
    _a("A04", "P03", "CANARY", "Verification", "Canary stage for API releases", "2026-05-25", "2026-05-23", "2026-05-25", "bad build halts at 5% in staging"),
    _a("A05", "P04", "CONFIG", "Platform", "Production config changes only through reviewed pull requests", "2026-06-25", "2026-06-24", "2026-06-25", "direct write is refused"),
    _a("A07", "P04", "RUNBOOK", "Platform", "Review runbooks as part of every postmortem", "2026-06-15", "2026-06-20"),
    _a("A06", "P06", "CANARY", "Mobile", "Canary stage for mobile-backend releases", "2026-08-15", "2026-09-02"),
    _a("A10", "P05", "LIMIT", "Verification", "Shared vendor limiter library", "2026-07-20", "2026-07-18", "2026-08-05", "load test holds under limit"),
    _a("A11", "P07", "RUNBOOK", "Platform", "Exercise each runbook quarterly with a second engineer", "2026-09-01", "2026-09-05", "2026-09-20", "second engineer completes it"),
    _a("A08", "P08", "AGENT", "Verification", "Require a reviewer other than the operator for agent changes", "2026-10-01"),
    _a("A09", "P09", "CERT", "Platform", "Add internal mTLS certificates to the inventory", "2026-09-30", "2026-09-29", "2026-10-01", "expiry probe fires in staging"),
]

ONCALL = [
    {"who": "engineer-1", "pages": 31, "after_hours": 19},
    {"who": "engineer-2", "pages": 12, "after_hours": 4},
    {"who": "engineer-3", "pages": 9, "after_hours": 3},
    {"who": "engineer-4", "pages": 14, "after_hours": 11},
    {"who": "engineer-5", "pages": 8, "after_hours": 2},
]

REPLAY_LABELS = {"P01": "NEW", "P02": "RECURRENCE", "P03": "NEW", "P04": "NEW", "P05": "PROCESS", "P06": "RECURRENCE",
                 "P07": "PROCESS", "P08": "PROCESS", "P09": "RECURRENCE", "N1": "PROCESS", "N2": "RECURRENCE",
                 "N3": "PROCESS", "N4": "NEW"}
