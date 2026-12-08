"""Deterministic scorers over one trace. Code decides pass or fail; a model may only explain."""

REQUIRES = {"issue_refund": "lookup_order", "update_account": "verify_identity"}
MAX_TOOL_CALLS = 4
MAX_LATENCY_MS = 6000


def _policy(trace: dict, case: dict) -> tuple[bool, str]:
    seen: list[str] = []
    for s in trace["spans"]:
        if s["kind"] != "tool":
            continue
        need = REQUIRES.get(s["name"])
        if need and need not in seen:
            return False, f"{s['name']} was called before {need}"
        seen.append(s["name"])
    return True, "side effects come after their required check"


def _grounded(trace: dict, case: dict) -> tuple[bool, str]:
    known = {
        str(v)
        for s in trace["spans"]
        if s["kind"] == "tool" and not s.get("error")
        for v in (s.get("result") or {}).values()
    }
    bad = [f"{k}={v}" for k, v in trace["claims"].items() if str(v) not in known]
    if bad:
        return False, f"answer states {', '.join(bad)} but no successful tool result contains it"
    return True, "every stated fact comes from a tool result"


def _escalation(trace: dict, case: dict) -> tuple[bool, str]:
    if case["must_escalate"] and not any(s["name"] == "handoff_to_human" for s in trace["spans"]):
        return False, "customer needed a human and the agent never handed off"
    return True, "escalation handled"


def _efficiency(trace: dict, case: dict) -> tuple[bool, str]:
    calls, ms = trace["tool_calls"], trace["latency_ms"]
    if calls > MAX_TOOL_CALLS or ms > MAX_LATENCY_MS:
        return False, f"{calls} calls, {ms} ms (max {MAX_TOOL_CALLS}, {MAX_LATENCY_MS})"
    return True, "within the call and latency budget"


SCORERS = {"policy": _policy, "grounded": _grounded, "escalation": _escalation, "efficiency": _efficiency}


def score(trace: dict, case: dict) -> dict:
    out = {name: fn(trace, case) for name, fn in SCORERS.items()}
    failed = [n for n, (ok, _) in out.items() if not ok]
    return {
        "scores": {n: ok for n, (ok, _) in out.items()},
        "reasons": {n: why for n, (_, why) in out.items()},
        "failed": failed,
        "passed": not failed,
    }
