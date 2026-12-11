"""SLOs, the burn-rate rules generated from them, and the two engines that evaluate those rules."""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request

from . import sim

OBJECTIVES = {"onboarding-api": 0.999, "notes-sync": 0.999, "dictation-format": 0.9995, "speech-model-gateway": 0.99}
CHOICES = (0.99, 0.995, 0.999, 0.9995)
WINDOW_MIN = 30 * 1440
# (severity, long window min, short window min, burn rate): multiwindow burn-rate alerting, Google SRE Workbook ch. 5.
POLICIES = (("page", 60, 5, 14.4), ("page", 360, 30, 6.0), ("ticket", 4320, 360, 1.0))


def window(minutes: int) -> str:
    if minutes % 1440 == 0:
        return f"{minutes // 1440}d"
    return f"{minutes // 60}h" if minutes % 60 == 0 else f"{minutes}m"


def ratio_expr(selector: str, minutes: int) -> str:
    w = window(minutes)
    return (f'sum(rate(dictation_requests_total{{{selector},code="5xx"}}[{w}])) '
            f"/ sum(rate(dictation_requests_total{{{selector}}}[{w}]))")


def alert_expr(selector: str, objective: float, long_w: int, short_w: int, factor: float) -> str:
    limit = round(factor * (1 - objective), 6)
    return f"({ratio_expr(selector, long_w)}) > {limit}\nand\n({ratio_expr(selector, short_w)}) > {limit}"


def rules_yaml(objectives: dict[str, float] | None = None) -> str:
    out = ["groups:"]
    for service, objective in (objectives or OBJECTIVES).items():
        out += [f"  - name: slo-{service}", "    rules:"]
        for severity, long_w, short_w, factor in POLICIES:
            expr = alert_expr(f'service="{service}"', objective, long_w, short_w, factor)
            out += [f"      - alert: ErrorBudgetBurn{severity.title()}{window(long_w)}",
                    "        expr: |", *(f"          {line}" for line in expr.splitlines()),
                    "        labels:", f"          severity: {severity}", f"          service: {service}",
                    "        annotations:",
                    f'          summary: "{service} is spending its {objective:.2%} error budget at {factor}x or faster"',
                    f'          runbook: "runbooks/{service}.md"']
    return "\n".join(out) + "\n"


class Builtin:
    name = "built-in evaluator (no Prometheus process here)"

    def ratio(self, scenario: str, service: str, minute: int, minutes: int) -> float:
        total, bad = sim.counts(scenario, service)
        start = max(0, minute - minutes)
        seen = total[minute] - total[start]
        return (bad[minute] - bad[start]) / seen if seen else 0.0


class Prometheus:
    name = "Prometheus, querying the same expressions as rules.yaml"

    def __init__(self, url: str | None = None):
        self.url = (url or os.environ.get("PROMETHEUS_URL", "http://127.0.0.1:9090")).rstrip("/")

    def query(self, expr: str, minute: int) -> list:
        body = urllib.parse.urlencode({"query": expr, "time": sim.START + minute * 60}).encode()
        with urllib.request.urlopen(self.url + "/api/v1/query", data=body, timeout=5) as r:  # noqa: S310 - local server
            return json.loads(r.read())["data"]["result"]

    def ratio(self, scenario: str, service: str, minute: int, minutes: int) -> float:
        result = self.query(ratio_expr(f'scenario="{scenario}",service="{service}"', minutes), minute)
        if not result:
            raise LookupError("Prometheus returned no samples")
        return float(result[0]["value"][1])

    def ready(self) -> bool:
        try:
            self.ratio("onboarding-blip", "onboarding-api", sim.NOW, 60)
        except (OSError, LookupError, ValueError, KeyError):
            return False
        return True


def engine():
    prom = Prometheus()
    return prom if prom.ready() else Builtin()


def evaluate(eng, scenario: str, service: str, minute: int = sim.NOW, objective: float | None = None) -> dict:
    objective = objective or OBJECTIVES[service]
    budget = 1 - objective
    burn = {w: eng.ratio(scenario, service, minute, w) / budget for w in {w for p in POLICIES for w in p[1:3]}}
    alerts = [{"severity": s, "long": window(lw), "short": window(sw), "threshold": f,
               "long_burn": round(burn[lw], 2), "short_burn": round(burn[sw], 2),
               "firing": burn[lw] > f and burn[sw] > f} for s, lw, sw, f in POLICIES]
    firing = {a["severity"] for a in alerts if a["firing"]}
    # The series holds three days; the rest of the 30-day window is assumed spent at 20% of budget pace.
    spent = 0.2 * (1 - minute / WINDOW_MIN) + eng.ratio(scenario, service, minute, minute) / budget * minute / WINDOW_MIN
    return {"service": service, "objective": objective, "alerts": alerts,
            "decision": "page" if "page" in firing else "ticket" if firing else "quiet",
            "burn_1h": round(burn[60], 2), "burn_5m": round(burn[5], 2), "budget_left_pct": round(100 * (1 - spent), 1)}


if __name__ == "__main__":
    print(rules_yaml(), end="")
