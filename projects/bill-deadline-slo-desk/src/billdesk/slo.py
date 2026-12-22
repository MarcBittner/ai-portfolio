"""SLO arithmetic over hourly (total, bad) counts."""

WINDOW_HOURS = 30 * 24

# Multiwindow burn-rate pairs from the Google SRE Workbook, "Alerting on SLOs".
ALERTS = (("page", 1, 5 / 60, 14.4), ("page", 6, 0.5, 6.0), ("ticket", 72, 6, 1.0))


def error_ratio(series, hours):
    hours = max(1, round(hours))
    total = sum(t for t, _ in series[-hours:])
    bad = sum(b for _, b in series[-hours:])
    return bad / total if total else 0.0


def budget_left(series, target):
    """Share of the 30-day error budget still unspent. Negative means overspent."""
    return 1 - error_ratio(series, WINDOW_HOURS) / (1 - target)


def burn(series, target, hours):
    return error_ratio(series, hours) / (1 - target)


def alert(series, target):
    """Both windows must burn fast. The data is hourly, so windows under an hour read the latest hour."""
    for severity, long, short, limit in ALERTS:
        if burn(series, target, long) > limit and burn(series, target, short) > limit:
            return severity
    return "ok"


def prometheus_rules(stages):
    lines = ["groups:", "- name: bill-pipeline-slo", "  rules:"]
    for key, s in stages.items():
        budget = round(1 - s["target"], 6)
        for severity, long, short, limit in ALERTS:
            lw = f"{long}h"
            sw = f"{round(short * 60)}m" if short < 1 else f"{short}h"
            ratio = (
                'sum(rate(bill_stage_failed_total{{stage="{k}"}}[{w}])) / '
                'sum(rate(bill_stage_total{{stage="{k}"}}[{w}]))'
            )
            expr = " and ".join(f"({ratio.format(k=key, w=w)} > {limit} * {budget})" for w in (lw, sw))
            lines += [
                f"  - alert: {key.title()}BudgetBurn{long}h",
                f"    expr: '{expr}'",
                "    labels:",
                f"      severity: {severity}",
                f"      stage: {key}",
                "    annotations:",
                f"      summary: '{s['name']} is burning its error budget more than {limit}x too fast'",
            ]
    return "\n".join(lines) + "\n"
