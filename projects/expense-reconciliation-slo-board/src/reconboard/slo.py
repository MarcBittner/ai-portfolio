"""SLIs, SLOs, error-budget burn and the Managed Service for Prometheus rules generated from them."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import accumulate

WINDOW_DAYS = 30


@dataclass(frozen=True)
class SLO:
    service: str
    objective: float
    sli: str

    @property
    def budget(self) -> float:
        return round(1 - self.objective, 6)


SLOS = {s.service: s for s in (
    SLO("card-authorization", 0.9995, "card authorizations answered without a platform error in under 1.5 s"),
    SLO("reconciliation", 0.999, "card transactions matched to a ledger entry, same amount, within 15 minutes"),
    SLO("spend-controls", 0.999, "spend policy decisions returned without a platform error"),
    SLO("accounting-export", 0.995, "expenses delivered to the accounting system on the first attempt"),
)}

# (severity, long window min, short window min, burn rate): multiwindow burn-rate alerting, Google SRE Workbook ch. 5.
POLICIES = (("page", 60, 5, 14.4), ("page", 360, 30, 6.0), ("ticket", 4320, 360, 1.0))


class Series:
    """Per-minute (total, bad) request counts with O(1) window sums."""

    def __init__(self, total: list[int], bad: list[int]):
        self.total, self.bad = total, bad
        self._t = [0, *accumulate(total)]
        self._b = [0, *accumulate(bad)]

    def ratio(self, end: int, minutes: int) -> float:
        start = max(0, end - minutes)
        total = self._t[end] - self._t[start]
        return (self._b[end] - self._b[start]) / total if total else 0.0


def burn(series: Series, slo: SLO, end: int, minutes: int) -> float:
    return series.ratio(end, minutes) / slo.budget


def evaluate(series: Series, slo: SLO, end: int) -> dict:
    alerts = []
    for severity, long_w, short_w, factor in POLICIES:
        long_b, short_b = burn(series, slo, end, long_w), burn(series, slo, end, short_w)
        alerts.append({"severity": severity, "long_min": long_w, "short_min": short_w, "threshold": factor,
                       "long_burn": round(long_b, 2), "short_burn": round(short_b, 2),
                       "firing": long_b >= factor and short_b >= factor})
    firing = [a["severity"] for a in alerts if a["firing"]]
    # The series holds three days; the rest of the 30-day window is assumed to be on budget at 20% burn.
    seen = min(end, len(series.total))
    spent = 0.2 * (1 - seen / (WINDOW_DAYS * 1440)) + burn(series, slo, end, seen) * seen / (WINDOW_DAYS * 1440)
    return {"service": slo.service, "objective": slo.objective, "sli": slo.sli,
            "decision": "page" if "page" in firing else "ticket" if firing else "quiet",
            "burn_1h": round(burn(series, slo, end, 60), 2), "burn_5m": round(burn(series, slo, end, 5), 2),
            "budget_left_pct": round(100 * (1 - spent), 1), "alerts": alerts}


def _w(minutes: int) -> str:
    if minutes % 1440 == 0:
        return f"{minutes // 1440}d"
    return f"{minutes // 60}h" if minutes % 60 == 0 else f"{minutes}m"


def prometheus_rules() -> str:
    """A Managed Service for Prometheus `Rules` resource. Assumes a counter payments_requests_total{service,outcome}."""
    out = ["apiVersion: monitoring.googleapis.com/v1", "kind: Rules", "metadata:", "  name: payments-slo",
           "  namespace: payments", "spec:", "  groups:"]
    for slo in SLOS.values():
        out += [f"    - name: slo-{slo.service}", "      interval: 60s", "      rules:"]
        for w in sorted({w for p in POLICIES for w in p[1:3]}):
            sel = f'service="{slo.service}"'
            out += [f"        - record: slo:error_ratio:rate{_w(w)}",
                    "          expr: |",
                    f'            sum(rate(payments_requests_total{{{sel},outcome="error"}}[{_w(w)}]))',
                    f"            / sum(rate(payments_requests_total{{{sel}}}[{_w(w)}]))",
                    "          labels:", f"            service: {slo.service}"]
        for severity, long_w, short_w, factor in POLICIES:
            sel = f'{{service="{slo.service}"}}'
            limit = round(factor * slo.budget, 6)
            out += [f"        - alert: ErrorBudgetBurn{severity.title()}{_w(long_w)}",
                    "          expr: |",
                    f"            slo:error_ratio:rate{_w(long_w)}{sel} > {limit}",
                    f"            and slo:error_ratio:rate{_w(short_w)}{sel} > {limit}",
                    "          labels:", f"            severity: {severity}", f"            service: {slo.service}",
                    "          annotations:",
                    f'            summary: "{slo.service} is burning its error budget at {factor}x or faster"']
    return "\n".join(out) + "\n"
