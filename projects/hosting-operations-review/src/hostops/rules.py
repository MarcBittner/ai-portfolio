"""Every number and every yes/no on the screen comes from here, never from a model."""

from .data import PRACTICES

WINDOW_MINUTES = 30 * 24 * 60


def budget_minutes(slo: float) -> float:
    return WINDOW_MINUTES * (100 - slo) / 100


def service_view(s: dict) -> dict:
    budget = budget_minutes(s["slo"])
    left = round(100 * (budget - s["bad_minutes"]) / budget)
    missing = [label for key, label in PRACTICES.items() if key not in s["practices"]]
    return {**s, "availability": round(100 * (1 - s["bad_minutes"] / WINDOW_MINUTES), 3),
            "budget_minutes": round(budget), "budget_left": left,
            "state": "frozen" if left <= 0 else "watch" if left < 40 else "healthy",
            "missing": missing, "adopted": len(PRACTICES) - len(missing), "of": len(PRACTICES)}


def change_view(change: dict, service: dict) -> dict:
    view = service_view(service)
    reasons = []
    if change["touches_data"]:
        reasons.append("touches stored data")
    if change["business_hours"]:
        reasons.append("runs in business hours")
    if view["budget_left"] < 40:
        left = view["budget_left"]
        reasons.append("error budget is spent" if left <= 0 else f"only {left}% of error budget left")
    blockers = []
    if not change["rollback"].strip():
        blockers.append("No rollback step written")
    if view["state"] == "frozen":
        blockers.append("Error budget is spent: only reliability fixes may ship")
    return {**change, "service_name": service["name"], "risk": ["low", "medium", "high", "high"][len(reasons)],
            "reasons": reasons, "blockers": blockers if change["status"] == "waiting" else []}


def alarms(service: dict) -> str:
    """Terraform for the two burn-rate alarms of a service, identical on every platform."""
    allowed = (100 - service["slo"]) / 100
    blocks = []
    for name, window, burn, action in (("fast", 3600, 14.4, "page"), ("slow", 21600, 6.0, "ticket")):
        blocks.append(f'''resource "aws_cloudwatch_metric_alarm" "{service["id"].replace("-", "_")}_{name}_burn" {{
  alarm_name          = "{service["id"]}-{name}-burn"
  namespace           = "HomecareSLO"
  metric_name         = "ErrorRatio"
  dimensions          = {{ Service = "{service["id"]}" }}
  statistic           = "Average"
  period              = {window}
  evaluation_periods  = 1
  comparison_operator = "GreaterThanThreshold"
  threshold           = {round(burn * allowed, 4)}
  alarm_actions       = [var.{action}_topic_arn]
}}''')
    return "\n\n".join(blocks)


def money(rows: list[dict], savings: list[dict], taken: set[str]) -> dict:
    out = []
    for r in rows:
        saved = sum(s["monthly"] for s in savings if s["platform"] == r["platform"] and s["id"] in taken)
        forecast = r["forecast"] - saved
        out.append({**r, "forecast": forecast, "gap": forecast - r["budget"]})
    budget = sum(r["budget"] for r in out)
    forecast = sum(r["forecast"] for r in out)
    return {"platforms": out, "budget": budget, "forecast": forecast, "gap": forecast - budget,
            "savings": [{**s, "taken": s["id"] in taken} for s in savings]}
