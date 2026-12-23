"""Error budget, alert hygiene and disk forecast."""

import yaml

WINDOW_MIN = 30 * 24 * 60
FAST_BURN = 14.4


def budget(target_pct, bad_minutes_30d, bad_minutes_1h):
    allowed = WINDOW_MIN * (1 - target_pct / 100)
    return {
        "target_pct": target_pct,
        "allowed_minutes": round(allowed, 1),
        "used_minutes": bad_minutes_30d,
        "left_pct": round(100 * (1 - bad_minutes_30d / allowed)),
        "burn_rate_1h": round(bad_minutes_1h / 60 / (1 - target_pct / 100), 1),
    }


def alert_verdict(fired, acted):
    if fired == 0:
        return "keep", "Quiet. Test that it can still fire."
    if acted == 0:
        return "remove", "Never led to action. Turn it into a dashboard panel."
    if acted / fired < 0.3:
        return "tune", "Mostly noise. Raise the threshold or require it to hold longer."
    return "keep", "Usually needs a person."


def alerts(rows):
    out = []
    for name, fired, acted in rows:
        verdict, why = alert_verdict(fired, acted)
        out.append({"name": name, "fired": fired, "acted": acted, "verdict": verdict, "why": why})
    return out


def burn_rate_rule(service, target_pct):
    limit = round(FAST_BURN * (1 - target_pct / 100), 6)
    expr = (f'(sli:error_ratio:rate1h{{service="{service}"}} > {limit}) and '
            f'(sli:error_ratio:rate5m{{service="{service}"}} > {limit})')
    return yaml.safe_dump({"groups": [{"name": f"{service}-slo", "rules": [{
        "alert": "ErrorBudgetFastBurn", "expr": expr, "for": "2m", "labels": {"severity": "page"},
        "annotations": {"summary": f"{service} is using 2% of its 30 day error budget per hour"}}]}]},
        sort_keys=False, width=200)


def days_to_watermark(used_gb, total_gb, growth_gb, watermark_pct):
    room = total_gb * watermark_pct / 100 - used_gb
    if room <= 0:
        return 0
    return None if growth_gb <= 0 else int(room / growth_gb)
