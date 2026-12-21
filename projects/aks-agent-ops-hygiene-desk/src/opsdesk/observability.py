"""Duty 2: trends and early warnings that surface risk before it is an incident."""
from __future__ import annotations

from .fleet import WORKLOADS, series

TOKEN_QUOTA_K = 9000.0
SLOPE_RISE_PCT = 4.0


def fit(y: list[float]) -> tuple[float, float]:
    n = len(y)
    xs = range(n)
    mx, my = (n - 1) / 2, sum(y) / n
    den = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (v - my) for x, v in zip(xs, y, strict=True)) / den
    return slope, my - slope * mx


def days_to(limit: float, y: list[float]) -> int | None:
    slope, icpt = fit(y)
    if slope <= 0:
        return None
    d = (limit - icpt) / slope - (len(y) - 1)
    return max(0, round(d))


def kql(workload: str, signal: str) -> str:
    q = {
        "error_pct": f"ContainerLogV2 | where PodName startswith '{workload}' and LogMessage has 'status=5' | summarize errors=count() by bin(TimeGenerated, 1d)",
        "p95_ms": f"AppRequests | where cloud_RoleName == '{workload}' | summarize p95=percentile(DurationMs, 95) by bin(TimeGenerated, 1d)",
        "tokens_k": f"AppEvents | where Name == 'llm_call' and cloud_RoleName == '{workload}' | summarize tokens=sum(todouble(Measurements.tokens))/1000 by bin(TimeGenerated, 1d)",
    }
    return q[signal]


def warnings() -> list[dict]:
    out = []
    total_tokens = [0.0] * 14
    for w in WORKLOADS:
        s = series(w["id"])
        total_tokens = [a + b for a, b in zip(total_tokens, s["tokens_k"], strict=True)]
        e_slope, _ = fit(s["error_pct"])
        if e_slope > 0.003 and s["error_pct"][-1] > 1.8 * s["error_pct"][0]:
            out.append({"workload": w["id"], "signal": "error_pct", "severity": "high", "headline": f"error rate has climbed from {s['error_pct'][0]}% to {s['error_pct'][-1]}% over 14 days",
                        "why_it_matters": "the trend spends the monthly error budget before the month ends", "action": "open a reliability ticket and bisect the last two rollouts",
                        "kql": kql(w["id"], "error_pct")})
        l_slope, _ = fit([float(x) for x in s["p95_ms"]])
        if w["p95_ms"] > 0 and l_slope * 13 / w["p95_ms"] * 100 > SLOPE_RISE_PCT:
            out.append({"workload": w["id"], "signal": "p95_ms", "severity": "medium", "headline": f"p95 latency up {round(l_slope * 13 / w['p95_ms'] * 100)}% across the window",
                        "why_it_matters": "agent calls queue up before timeouts show in the error rate", "action": "compare tool-call latency per step", "kql": kql(w["id"], "p95_ms")})
        if w["mem_pct"] >= 85:
            out.append({"workload": w["id"], "signal": "memory", "severity": "high", "headline": f"memory at {w['mem_pct']}% of the container limit with {w['restarts_7d']} restarts in 7 days",
                        "why_it_matters": "OOM kills look like random agent failures", "action": "raise the limit one step and profile the context buffer",
                        "kql": f"InsightsMetrics | where Name == 'memoryWorkingSetBytes' and Tags has '{w['id']}' | summarize max(Val) by bin(TimeGenerated, 1h)"})
    d = days_to(TOKEN_QUOTA_K, total_tokens)
    if d is not None and d <= 45:
        out.append({"workload": "all agents", "signal": "tokens_k", "severity": "high" if d <= 14 else "medium", "headline": f"daily token use reaches the provider quota of {int(TOKEN_QUOTA_K)}k in about {d} days",
                    "why_it_matters": "agents start failing together when the quota is hit", "action": "request a quota raise or add a second provider key now", "kql": kql("*", "tokens_k"), "days_to_limit": d})
    return sorted(out, key=lambda x: {"high": 0, "medium": 1}.get(x["severity"], 2))


def usage() -> dict:
    rows = []
    for w in WORKLOADS:
        s = series(w["id"])
        slope, _ = fit(s["tokens_k"])
        rows.append({"workload": w["id"], "tokens_k": s["tokens_k"], "growth_pct_per_day": round(100 * slope / (sum(s["tokens_k"]) / 14), 1)})
    return {"quota_k": TOKEN_QUOTA_K, "rows": rows}
