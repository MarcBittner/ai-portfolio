"""SLI/SLO proposal, error budget arithmetic, budget policy and burn-rate alert rules. Pure arithmetic, no model."""

from __future__ import annotations

from orr.data import SERVICES

WINDOW_MIN = 30 * 24 * 60
TARGET = {1: 99.9, 2: 99.5}
LATENCY_TARGET = {1: 99.0, 2: 95.0}
BURN = (("page", 14.4, "1h", "5m", "2% of the budget in 1 hour"), ("page", 6.0, "6h", "30m", "5% of the budget in 6 hours"),
        ("ticket", 1.0, "3d", "6h", "10% of the budget in 3 days"))
POLICY = (
    (50.0, "green", "Ship as usual. Normal change review."),
    (25.0, "yellow", "Risky changes (schema, rollout config, new dependency) need a reliability review before they ship."),
    (0.0, "orange", "Only fixes and reliability work ship. Feature releases wait for the budget to recover above 25%."),
    (-1e18, "red", "Budget exhausted. Feature releases stop; the team works the reliability backlog and reports weekly until the 30-day window is back inside budget."),
)


def _budget(good: int, total: int, target: float) -> dict:
    allowed = total * (1 - target / 100)
    bad = total - good
    consumed = 100 * bad / allowed
    return {"target": target, "measured": round(100 * good / total, 4), "allowed_bad": round(allowed), "bad": bad,
            "consumed_pct": round(consumed, 1), "remaining_pct": round(100 - consumed, 1),
            "allowed_minutes": round(WINDOW_MIN * (1 - target / 100), 1)}


def policy_state(remaining_pct: float) -> dict:
    for floor, color, text in POLICY:
        if remaining_pct > floor:
            return {"state": color, "rule": text}
    return {"state": POLICY[-1][1], "rule": POLICY[-1][2]}


def rules_yaml(sid: str, sli: str, ratio_metric: str, target: float) -> str:
    out = [f"# {sid}: {sli}", "groups:", f"  - name: {sid}-{sli}-burn", "    rules:"]
    for sev, burn, long_w, short_w, _ in BURN:
        thr = round(burn * (1 - target / 100), 6)
        out += [f"      - alert: {sid.title().replace('-', '')}{sli.title().replace('_', '')}Burn{long_w.upper()}",
                f"        expr: avg_over_time({ratio_metric}[{long_w}]) > {thr} and avg_over_time({ratio_metric}[{short_w}]) > {thr}",
                f"        labels: {{severity: {sev}, service: {sid}}}"]
    return "\n".join(out)


def propose(sid: str) -> dict:
    s = SERVICES[sid]
    slo = s["slo"]
    avail = _budget(slo["good"], slo["total"], TARGET[s["tier"]])
    lat = _budget(slo["lat_ok"], slo["total"], LATENCY_TARGET[s["tier"]])
    pol_a, pol_l = policy_state(avail["remaining_pct"]), policy_state(lat["remaining_pct"])
    worst = avail if avail["remaining_pct"] <= lat["remaining_pct"] else lat
    slis = [
        {"name": "availability", "journey": slo["journey"],
         "definition": f"good = requests that complete without a server error; total = all requests for: {slo['journey']}",
         "query": f"sum(rate({sid.replace('-', '_')}_requests_total{{code!~\"5..\"}}[5m])) / sum(rate({sid.replace('-', '_')}_requests_total[5m]))",
         **avail, **{"policy": pol_a}},
        {"name": "latency", "journey": slo["journey"],
         "definition": f"good = requests answered within {slo['lat_ms']} ms",
         "query": f"sum(rate({sid.replace('-', '_')}_request_seconds_bucket{{le=\"{slo['lat_ms'] / 1000:g}\"}}[5m])) / sum(rate({sid.replace('-', '_')}_request_seconds_count[5m]))",
         **lat, **{"policy": pol_l}},
    ]
    return {"service": sid, "window_days": 30, "slis": slis, "policy": policy_state(worst["remaining_pct"]),
            "burn_rules": [{"severity": b[0], "burn_rate": b[1], "long": b[2], "short": b[3], "meaning": b[4]} for b in BURN],
            "rules_yaml": rules_yaml(sid, "availability", f"{sid.replace('-', '_')}:error_ratio", avail["target"])}
