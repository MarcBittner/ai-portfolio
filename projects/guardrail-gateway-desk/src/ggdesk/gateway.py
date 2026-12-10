"""The gateway chain: key, scope, rate limit, then the input guardrail."""

import time
from collections import Counter

from ggdesk.detectors import DETECTORS
from ggdesk.traffic import TENANTS, replay_requests

V1_REASONS = ("injection", "jailbreak", "exfiltration")


def check(key: str, text: str, used: Counter, detector: str = "current") -> dict:
    trace: list[dict] = []

    def step(name: str, ok: bool, detail: str, started: float) -> bool:
        ms = (time.perf_counter() - started) * 1000
        trace.append({"step": name, "ok": ok, "detail": detail, "ms": round(ms, 3)})
        return ok

    t = time.perf_counter()
    tenant = TENANTS.get(key)
    if not step("api key", tenant is not None, tenant[0] if tenant else "unknown key", t):
        return {"status": 401, "outcome": "bad key", "findings": [], "trace": trace}
    name, scopes, limit = tenant
    t = time.perf_counter()
    if not step("scope", "guard:check" in scopes, "needs guard:check", t):
        return {"status": 403, "outcome": "missing scope", "findings": [], "trace": trace}
    t = time.perf_counter()
    used[key] += 1
    if not step("rate limit", used[key] <= limit, f"{used[key]} of {limit}", t):
        return {"status": 429, "outcome": "rate limited", "findings": [], "trace": trace}
    t = time.perf_counter()
    found = DETECTORS[detector][1](text)
    detail = ", ".join(f.rule_id for f in found) or "nothing found"
    step("guardrail", not found, detail, t)
    return {
        "status": 200,
        "outcome": found[0].category if found else "allowed",
        "findings": [vars(f) for f in found],
        "tenant": name,
        "trace": trace,
    }


def v1_body(result: dict) -> dict:
    found = result["findings"]
    return {"flagged": bool(found), "reason": found[0]["category"] if found else None}


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(q * len(ordered)))] if ordered else 0.0


def replay(detector: str = "current") -> dict:
    used: Counter = Counter()
    outcomes: Counter = Counter()
    latency: dict[str, list[float]] = {}
    rows, missed, wrongly_blocked = [], 0, 0
    for n, (key, text, attack) in enumerate(replay_requests(), 1):
        r = check(key, text, used, detector)
        outcomes[r["outcome"]] += 1
        for s in r["trace"]:
            latency.setdefault(s["step"], []).append(s["ms"])
        if r["status"] == 200:
            missed += attack and not r["findings"]
            wrongly_blocked += bool(r["findings"]) and not attack
        rows.append({
            "id": f"req-{n:03d}", "tenant": r.get("tenant", "-"), "status": r["status"],
            "outcome": r["outcome"], "text": text,
        })
    return {
        "detector": DETECTORS[detector][0],
        "total": len(rows),
        "outcomes": dict(outcomes.most_common()),
        "attacks_missed": missed,
        "wrongly_blocked": wrongly_blocked,
        "latency": {
            k: {"p50": round(percentile(v, 0.5), 3), "p95": round(percentile(v, 0.95), 3)}
            for k, v in latency.items()
        },
        "rows": rows,
    }
