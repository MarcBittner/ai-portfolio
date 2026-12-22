"""SLIs, error budgets and multiwindow burn-rate alerts (Google SRE Workbook, "Alerting on SLOs", ch. 5)."""

from dataclasses import dataclass

WINDOW_DAYS = 30


@dataclass(frozen=True)
class Service:
    key: str
    name: str
    squad: str
    sli: str
    target: float
    per_minute: int
    spent_before: float
    baseline: float

    @property
    def budget_ratio(self) -> float:
        return 1 - self.target


SERVICES = (
    Service("click-redirect", "Click redirect", "Tracking", "clicks redirected without a 5xx", 0.9995, 42000, 0.18, 0.00006),
    Service("conversion-api", "Conversion tracking API", "Tracking", "conversion postbacks accepted and stored", 0.999, 3100, 0.31, 0.0002),
    Service("attribution-worker", "Attribution worker", "Attribution", "events attributed within 5 minutes", 0.995, 5200, 0.42, 0.001),
    Service("reporting-api", "Partner reporting API", "Reporting", "report queries answered under 2 s", 0.99, 640, 1.08, 0.004),
    Service("payout-run", "Partner payout run", "Payments", "payout lines calculated correctly first time", 0.999, 90, 0.79, 0.00012),
)
BY_KEY = {s.key: s for s in SERVICES}


@dataclass(frozen=True)
class Rule:
    severity: str
    long_min: int
    short_min: int
    factor: float


RULES = (
    Rule("page", 60, 5, 14.4),
    Rule("page", 360, 30, 6),
    Rule("ticket", 1440, 120, 3),
    Rule("ticket", 4320, 360, 1),
)


def burn(series: list[float], minutes: int, budget_ratio: float) -> float:
    """Burn rate over the last `minutes`: 1.0 spends exactly the whole budget in the SLO window."""
    tail = series[-minutes:]
    return sum(tail) / len(tail) / budget_ratio


def firing(series: list[float], service: Service) -> list[dict]:
    out = []
    for r in RULES:
        long, short = burn(series, r.long_min, service.budget_ratio), burn(series, r.short_min, service.budget_ratio)
        if long > r.factor and short > r.factor:
            out.append({"severity": r.severity, "long_min": r.long_min, "short_min": r.short_min, "factor": r.factor,
                        "long_burn": round(long, 1), "short_burn": round(short, 1)})
    return out


def budget_spent(series: list[float], service: Service) -> float:
    """Share of the 30-day budget used. Days older than the series are carried as `spent_before`."""
    return service.spent_before + sum(series) / (service.budget_ratio * WINDOW_DAYS * 1440)


def gate(spent: float, alerts: list[dict]) -> tuple[str, str]:
    if any(a["severity"] == "page" for a in alerts):
        return "HOLD", "A page is firing. Fix the service before shipping anything else to it."
    if spent >= 1:
        return "HOLD", "The 30-day error budget is used up. Only reliability fixes ship until it recovers."
    if spent >= 0.75:
        return "CAUTION", "Under a quarter of the budget is left. Ship by canary with a rollback ready."
    if alerts:
        return "CAUTION", "A slow burn has a ticket open. Ship by canary and watch it."
    return "SHIP", "There is budget left and nothing is burning."
