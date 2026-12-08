"""SLO culture kit: tiers, error budgets, multi-window burn-rate alerts."""
from __future__ import annotations

MONTH_MIN = 30 * 24 * 60
FAST_BURN, SLOW_BURN = 14.4, 6.0
SHORT_W, LONG_W = 5, 30

TIERS = {
    0: {"name": "Tier 0: deploy path and inference", "slo": 99.95, "latency_ms": 800,
        "policy": "Budget over 50% spent: freeze risky changes. Over 100%: reliability work only until it recovers."},
    1: {"name": "Tier 1: chain RPC and customer-facing reads", "slo": 99.9, "latency_ms": 1500,
        "policy": "Budget over 75% spent: freeze risky changes."},
    2: {"name": "Tier 2: build pipeline and internal tools", "slo": 99.5, "latency_ms": 5000,
        "policy": "Review at the weekly reliability meeting; no freeze."},
}


def budget_minutes(slo: float) -> float:
    return round(MONTH_MIN * (100 - slo) / 100, 1)


def burn(err_pct: float, slo: float) -> float:
    return err_pct / (100 - slo)


def window_burn(series: list[float], t: int, w: int, slo: float) -> float:
    seg = series[max(0, t - w + 1): t + 1]
    return burn(sum(seg) / len(seg), slo)


def burn_check(series: list[float], slo: float) -> dict:
    """First minute the single 5-minute rule pages, and whether the 5m+30m multi-window rule would also page."""
    single = multi = None
    peak_long = 0.0
    for t in range(len(series)):
        short, long_ = window_burn(series, t, SHORT_W, slo), window_burn(series, t, LONG_W, slo)
        peak_long = max(peak_long, long_)
        if single is None and short >= FAST_BURN:
            single = t
        if multi is None and short >= FAST_BURN and long_ >= SLOW_BURN:
            multi = t
    return {"single_window_page_at": single, "multi_window_page_at": multi, "peak_long_burn": round(peak_long, 2),
            "peak_short_burn": round(max(window_burn(series, t, SHORT_W, slo) for t in range(len(series))), 2)}


def budget_spent_pct(series: list[float], slo: float, base: float = 0.05) -> float:
    bad_minutes = sum(max(0.0, e - base) for e in series) / 100
    return round(100 * bad_minutes / budget_minutes(slo), 1)


def prometheus_rules(service: str, tier: int, error_ratio_metric: str | None = None) -> str:
    slo = TIERS[tier]["slo"]
    budget = round((100 - slo) / 100, 6)
    m = error_ratio_metric or f'sum(rate(http_requests_total{{service="{service}",code=~"5.."}}[{{w}}])) / sum(rate(http_requests_total{{service="{service}"}}[{{w}}]))'
    def q(w): return m.replace("{w}", w)
    return (
        f"groups:\n  - name: slo-{service}\n    rules:\n"
        f"      - alert: {service}_ErrorBudgetFastBurn\n"
        f"        expr: ({q('5m')}) > {FAST_BURN} * {budget} and ({q('30m')}) > {SLOW_BURN} * {budget}\n"
        f"        labels: {{severity: page, tier: \"{tier}\"}}\n"
        f"        annotations: {{summary: \"{service} burning its {slo}% budget at over {FAST_BURN}x\"}}\n"
        f"      - alert: {service}_ErrorBudgetSlowBurn\n"
        f"        expr: ({q('6h')}) > 1 * {budget}\n"
        f"        labels: {{severity: ticket, tier: \"{tier}\"}}\n"
    )


def kit() -> dict:
    from .generate import SERVICES
    return {
        "tiers": [{"tier": k, **v, "budget_minutes_30d": budget_minutes(v["slo"])} for k, v in TIERS.items()],
        "services": [{"id": s, "label": v["label"], "tier": v["tier"], "slo": TIERS[v["tier"]]["slo"],
                      "budget_minutes_30d": budget_minutes(TIERS[v["tier"]]["slo"])} for s, v in SERVICES.items()],
        "alerting": {"fast_burn": FAST_BURN, "slow_burn": SLOW_BURN, "short_window_min": SHORT_W, "long_window_min": LONG_W,
                     "rule": "Page only when the 5-minute and 30-minute windows both burn over their thresholds."},
    }
