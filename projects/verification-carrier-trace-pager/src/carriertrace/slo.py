"""Burn-rate alerting on one objective, overall and per carrier."""

from __future__ import annotations

from . import sim

OBJECTIVE = 0.999
# (severity, long window min, short window min, burn rate): multiwindow burn-rate alerting, Google SRE Workbook ch. 5.
POLICIES = (("page", 60, 5, 14.4), ("page", 360, 30, 6.0), ("ticket", 4320, 360, 1.0))


def window(minutes: int) -> str:
    if minutes % 1440 == 0:
        return f"{minutes // 1440}d"
    return f"{minutes // 60}h" if minutes % 60 == 0 else f"{minutes}m"


def evaluate(sc: sim.Scenario, carrier: str | None = None) -> dict:
    budget = 1 - OBJECTIVE
    alerts = []
    for severity, long_w, short_w, factor in POLICIES:
        lb, sb = sim.ratio(sc, long_w, carrier) / budget, sim.ratio(sc, short_w, carrier) / budget
        alerts.append({"severity": severity, "long": window(long_w), "short": window(short_w), "threshold": factor,
                       "long_burn": round(lb, 1), "short_burn": round(sb, 1), "firing": lb > factor and sb > factor})
    firing = {a["severity"] for a in alerts if a["firing"]}
    return {"carrier": carrier, "alerts": alerts, "burn_1h": alerts[0]["long_burn"],
            "decision": "page" if "page" in firing else "ticket" if firing else "quiet"}


def rules_yaml() -> str:
    out = ["groups:", "  - name: verify-api-slo", "    rules:"]
    for severity, long_w, short_w, factor in POLICIES:
        limit = round(factor * (1 - OBJECTIVE), 6)
        parts = [f'sum by (carrier) (rate(verify_requests_total{{slo="bad"}}[{window(w)}]))\n'
                 f"            / sum by (carrier) (rate(verify_requests_total[{window(w)}])) > {limit}" for w in (long_w, short_w)]
        out += [f"      - alert: VerifyBudgetBurn{severity.title()}{window(long_w)}",
                "        expr: |", f"          ({parts[0]})", "          and", f"          ({parts[1]})",
                "        labels:", f"          severity: {severity}",
                "        annotations:",
                '          summary: "{{ $labels.carrier }} checks are spending the 99.9% error budget"']
    return "\n".join(out) + "\n"
