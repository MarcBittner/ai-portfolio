"""Stage 1: design review. Each check reads one design fact and names the question a lead asks the author."""
from dataclasses import dataclass

SEV = {"critical": 3, "high": 2, "medium": 1}


@dataclass(frozen=True)
class Check:
    id: str
    title: str
    severity: str
    fact: str
    ok: object
    question: str


CHECKS = [
    Check("idem", "Writes are idempotent", "critical", "idempotency_key", lambda v: v is True,
          "A client retry after a timeout will write twice. What key makes the second write a no-op?"),
    Check("timeout", "Every outbound call has a timeout", "high", "call_timeout_ms",
          lambda v: isinstance(v, int) and 0 < v <= 5000,
          "What stops a slow dependency from holding every worker thread?"),
    Check("backoff", "Retries back off with jitter", "high", "retry", lambda v: v == "backoff+jitter",
          "Fixed or immediate retries turn a blip into a storm. What is the retry schedule?"),
    Check("dlq", "Queue has a dead-letter path", "high", "dead_letter_queue", lambda v: v is True,
          "Where does a poison message go after its last attempt, and who is paged?"),
    Check("index", "Hot query is covered by an index", "high", "hot_query_indexed", lambda v: v is True,
          "Which index serves the most frequent read, and what is its p99 at 10x rows?"),
    Check("scale", "Stateless tier scales horizontally", "medium", "stateless_workers", lambda v: v is True,
          "What breaks if a second instance starts, such as local cache, local files or sticky sessions?"),
    Check("slo", "A service level target exists", "medium", "slo", lambda v: bool(v),
          "What number tells on-call the change is hurting users?"),
    Check("obs", "Traces and metrics cover the new path", "medium", "observability",
          lambda v: v == "metrics+traces", "How will you see the failure before a customer reports it?"),
    Check("migrate", "Schema change is backward compatible", "high", "expand_contract_migration",
          lambda v: v is True, "Can the old version keep running while the migration is applied?"),
    Check("rollback", "Rollback is rehearsed", "high", "rollback_tested", lambda v: v is True,
          "When did anyone last roll this back, and how long did it take?"),
]

SAMPLES = {
    "sound": {
        "label": "Refund service: sound, one gap", "summary": "Refund requests are written once, queued, then posted to the ledger.",
        "facts": {"idempotency_key": True, "call_timeout_ms": 2000, "retry": "backoff+jitter",
                  "dead_letter_queue": True, "hot_query_indexed": True, "stateless_workers": True,
                  "slo": "99.9% of refunds posted within 30 s", "observability": "metrics+traces",
                  "expand_contract_migration": True, "rollback_tested": False},
    },
    "storm": {
        "label": "Quote service: fast to ship, retries unsafely",
        "summary": "Quotes are priced by calling three vendors; failures are retried until one answers.",
        "facts": {"idempotency_key": False, "call_timeout_ms": 30000, "retry": "immediate",
                  "dead_letter_queue": True, "hot_query_indexed": True, "stateless_workers": True,
                  "slo": "", "observability": "metrics", "expand_contract_migration": True,
                  "rollback_tested": True},
    },
    "prototype": {
        "label": "Prototype promoted to production",
        "summary": "A demo that worked is being pointed at real traffic next week.",
        "facts": {"idempotency_key": False, "call_timeout_ms": 0, "retry": "none",
                  "dead_letter_queue": False, "hot_query_indexed": False, "stateless_workers": False,
                  "slo": "", "observability": "logs", "expand_contract_migration": False,
                  "rollback_tested": False},
    },
}


def review(facts: dict) -> dict:
    findings = []
    lost = 0
    for c in CHECKS:
        if not c.ok(facts.get(c.fact)):
            findings.append({"id": c.id, "title": c.title, "severity": c.severity,
                             "read": f"{c.fact} = {facts.get(c.fact)!r}", "question": c.question})
            lost += SEV[c.severity]
    total = sum(SEV[c.severity] for c in CHECKS)
    score = round(100 * (total - lost) / total)
    crit = sum(f["severity"] == "critical" for f in findings)
    high = sum(f["severity"] == "high" for f in findings)
    if crit or high >= 3:
        verdict = "HOLD"
    elif findings:
        verdict = "SHIP WITH CONDITIONS"
    else:
        verdict = "SHIP"
    return {"score": score, "verdict": verdict, "findings": findings, "decision": decision(verdict, findings)}


def decision(verdict: str, findings: list) -> str:
    if not findings:
        return "Decision: ship. No open findings."
    first = sorted(findings, key=lambda f: -SEV[f["severity"]])[:3]
    lines = "; ".join(f"{f['title'].lower()} ({f['severity']})" for f in first)
    if verdict == "HOLD":
        return f"Decision: hold. Close before launch: {lines}. Speed is not traded against these."
    return f"Decision: ship behind a flag. Conditions, owner and date required for: {lines}."
