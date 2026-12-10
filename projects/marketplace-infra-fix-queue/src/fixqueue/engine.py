"""Detect problems, price them, and rank fixes. Every number shown comes from here, never from a model.

risk per month  = incidents per year x hours per incident x booking value per hour of the journeys hit / 12
worth per month = risk avoided + bill change (a fix that raises the bill subtracts)
rank            = worth per month / engineer days
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .estate import JOURNEYS, MONTHLY_BILL, SEASONS


@dataclass(frozen=True)
class Fix:
    id: str
    title: str
    area: str
    broken: Callable[[dict], bool]
    repair: dict
    evidence: str
    journeys: dict[str, float]
    incidents: tuple[float, float]  # per year: (normal, peak)
    hours: float
    bill_change: int  # USD per month saved; negative means the bill goes up
    days: int
    tradeoff: str
    terraform: str
    needs: tuple[str, ...] = ()


FIXES: tuple[Fix, ...] = (
    Fix("db-standby", "Add a standby database in a second zone", "reliability",
        lambda e: not e["rds"]["multi_az"], {"rds": {"multi_az": True}},
        "The bookings database runs in one zone (multi_az = false).",
        {"search": 1, "request": 1, "confirm": 1, "message": 1}, (1.0, 1.6), 4, -1150, 2,
        "The bill goes up. It buys a failover in minutes instead of a restore in hours.",
        'resource "aws_db_instance" "bookings" {\n  multi_az = true\n}'),
    Fix("restore-drill", "Test a database restore every month", "reliability",
        lambda e: e["rds"]["restore_tested_days"] > 90, {"rds": {"restore_tested_days": 0}},
        "The last restore test was {rds[restore_tested_days]} days ago.",
        {"request": 1, "confirm": 1}, (0.2, 0.2), 12, -60, 2,
        "A small monthly cost for a temporary copy. Untested backups are a guess.",
        'resource "aws_backup_restore_testing_plan" "bookings" {\n  schedule_expression = "cron(0 9 1 * ? *)"\n}'),
    Fix("db-proxy", "Pool database connections with RDS Proxy", "reliability",
        lambda e: e["rds"]["peak_connections_pct"] > 75 and not e["rds"]["rds_proxy"], {"rds": {"rds_proxy": True}},
        "Connections peak at {rds[peak_connections_pct]}% of the database limit.",
        {"search": 0.5, "request": 1, "confirm": 1}, (0.5, 5.0), 1.5, -220, 3,
        "One more hop and a small fee. It matters mostly when traffic triples.",
        'resource "aws_db_proxy" "bookings" {\n  engine_family = "POSTGRESQL"\n  require_tls   = true\n}'),
    Fix("api-autoscale", "Autoscale the API service and right-size it", "cost",
        lambda e: not e["ecs"]["autoscaling"], {"ecs": {"autoscaling": True, "tasks": 5}},
        "{ecs[tasks]} fixed API tasks average {ecs[avg_cpu_pct]}% CPU, with no scaling rule.",
        {"search": 1, "request": 1}, (0.2, 2.0), 1, 1900, 3,
        "Saves money in quiet months and adds capacity in busy ones. Needs a load test first.",
        'resource "aws_appautoscaling_policy" "api" {\n  target_tracking_scaling_policy_configuration {\n'
        '    target_value = 55\n  }\n}'),
    Fix("deploy-rollback", "Roll back a bad deploy automatically", "velocity",
        lambda e: not e["ci"]["auto_rollback"], {"ci": {"auto_rollback": True, "deploy_minutes": 12}},
        "A deploy takes {ci[deploy_minutes]} minutes and a bad one is reverted by hand.",
        {"search": 0.4, "request": 0.6, "confirm": 0.6, "message": 0.4}, (5.0, 6.0), 0.75, 0, 3,
        "Needs a health signal the pipeline can trust, so add the booking alarm first.",
        'resource "aws_ecs_service" "api" {\n  deployment_circuit_breaker {\n    enable   = true\n    rollback = true\n  }\n}',
        needs=("booking-alarm",)),
    Fix("booking-alarm", "Alert when swap confirmations start failing", "observability",
        lambda e: not e["alerts"]["booking_error_alarm"], {"alerts": {"booking_error_alarm": True}},
        "No alarm watches confirmation errors. Members report it before the team sees it.",
        {"confirm": 1, "request": 0.5}, (4.0, 5.0), 1, -15, 1,
        "Almost free. The threshold needs a week of tuning to avoid noise.",
        'resource "aws_cloudwatch_metric_alarm" "confirm_errors" {\n  threshold          = 2\n  evaluation_periods = 3\n}'),
    Fix("s3-endpoint", "Send S3 traffic around the NAT gateway", "cost",
        lambda e: not e["vpc"]["s3_gateway_endpoint"], {"vpc": {"s3_gateway_endpoint": True}},
        "{vpc[nat_gb_per_month]} GB a month of photo traffic to S3 is billed through NAT.",
        {}, (0, 0), 0, 1700, 1,
        "No real downside: the gateway endpoint is free.",
        'resource "aws_vpc_endpoint" "s3" {\n  service_name      = "com.amazonaws.us-west-2.s3"\n'
        '  vpc_endpoint_type = "Gateway"\n}'),
    Fix("photo-cache", "Cache listing photos properly at the CDN", "cost",
        lambda e: e["cloudfront"]["image_cache_hit_pct"] < 80, {"cloudfront": {"image_cache_hit_pct": 92}},
        "Only {cloudfront[image_cache_hit_pct]}% of listing photo requests are served from the CDN cache.",
        {"search": 0.3}, (0.5, 1.5), 1, 1300, 2,
        "Photo URLs must change when a photo changes, or hosts see stale pictures.",
        'resource "aws_cloudfront_cache_policy" "photos" {\n  min_ttl     = 86400\n  default_ttl = 2592000\n}'),
    Fix("ci-oidc", "Replace the long-lived admin key in CI", "security",
        lambda e: e["ci"]["static_admin_key"], {"ci": {"static_admin_key": False}},
        "The deploy pipeline holds a permanent key with administrator rights.",
        {"search": 1, "request": 1, "confirm": 1, "message": 1}, (0.05, 0.05), 48, 0, 2,
        "A leaked key is rare and very expensive. Short-lived roles remove the thing to leak.",
        'resource "aws_iam_openid_connect_provider" "ci" {\n  url = "https://token.actions.githubusercontent.com"\n}'),
    Fix("nonprod-hours", "Turn test environments off nights and weekends", "cost",
        lambda e: not e["nonprod"]["nights_and_weekends_off"], {"nonprod": {"nights_and_weekends_off": True}},
        "Test environments cost ${nonprod[monthly_usd]} a month and run all week.",
        {}, (0, 0), 0, 2400, 2,
        "Someone working late needs a one-command way to wake an environment.",
        'resource "aws_scheduler_schedule" "nonprod_stop" {\n  schedule_expression = "cron(0 20 ? * MON-FRI *)"\n}'),
    Fix("photo-dlq", "Keep failed photo uploads instead of dropping them", "reliability",
        lambda e: not e["lambda"]["resize_dead_letter_queue"], {"lambda": {"resize_dead_letter_queue": True}},
        "The photo resize function has no dead-letter queue, so a failed upload vanishes.",
        {"request": 0.1}, (3.0, 6.0), 2, -5, 1,
        "Someone has to watch the queue.",
        'resource "aws_lambda_function_event_invoke_config" "resize" {\n  maximum_retry_attempts = 2\n}'),
    Fix("log-lifecycle", "Expire old logs", "cost",
        lambda e: e["s3"]["log_lifecycle_days"] == 0, {"s3": {"log_lifecycle_days": 90}},
        "{s3[log_tb]} TB of logs are kept forever.",
        {}, (0, 0), 0, 900, 1,
        "Check the retention you owe for legal reasons before deleting anything.",
        'resource "aws_s3_bucket_lifecycle_configuration" "logs" {\n  rule {\n    expiration { days = 90 }\n  }\n}'),
)
BY_ID = {f.id: f for f in FIXES}

# Tempting savings, priced the same way so the trade is visible.
CUTS = {
    "drop-standby": {"title": "Remove the database standby", "saves": 1150, "needs_state": ("rds", "multi_az", True),
                     "journeys": {"search": 1, "request": 1, "confirm": 1, "message": 1}, "incidents": (1.0, 1.6), "hours": 4},
    "one-api-task": {"title": "Run the API on a single task", "saves": 1500, "needs_state": None,
                     "journeys": {"search": 1, "request": 1, "confirm": 1}, "incidents": (6.0, 12.0), "hours": 1},
    "smaller-ci": {"title": "Use smaller CI runners", "saves": 300, "needs_state": None,
                   "journeys": {}, "incidents": (0, 0), "hours": 0},
}


class PlanError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message, self.status = message, status


def risk_per_month(journeys: dict[str, float], incidents: tuple[float, float], hours: float, season: str) -> int:
    if season not in SEASONS:
        raise PlanError("unknown season", 404)
    value = sum(JOURNEYS[j]["per_hour"] * share for j, share in journeys.items()) * SEASONS[season]["traffic"]
    return round(incidents[season == "peak"] * hours * value / 12)


def price(fix: Fix, estate: dict, season: str) -> dict:
    risk = risk_per_month(fix.journeys, fix.incidents, fix.hours, season)
    worth = risk + fix.bill_change
    return {
        "id": fix.id, "title": fix.title, "area": fix.area, "evidence": fix.evidence.format(**estate),
        "risk": risk, "bill_change": fix.bill_change, "worth": worth, "days": fix.days,
        "per_day": round(worth / fix.days), "tradeoff": fix.tradeoff, "terraform": fix.terraform,
        "needs": list(fix.needs), "journeys": [JOURNEYS[j]["name"] for j in fix.journeys],
    }


def findings(estate: dict, season: str) -> list[dict]:
    found = [price(f, estate, season) for f in FIXES if f.broken(estate)]
    return sorted(found, key=lambda f: (-f["per_day"], f["id"]))


def plan(estate: dict, season: str, days: int, top: int = 5) -> list[dict]:
    """The next fixes in rank order that fit the engineer days. A fix pulls in what it depends on."""
    open_ = {f["id"]: f for f in findings(estate, season)}
    chosen: list[dict] = []
    left = days
    for f in open_.values():
        if f in chosen or f["worth"] <= 0:
            continue
        bundle = [open_[n] for n in f["needs"] if n in open_ and open_[n] not in chosen] + [f]
        cost = sum(b["days"] for b in bundle)
        if cost > left or len(chosen) + len(bundle) > top:
            continue
        chosen += bundle
        left -= cost
    return chosen


def totals(estate: dict, season: str) -> dict:
    found = findings(estate, season)
    saved = sum(f.bill_change for f in FIXES if not f.broken(estate))
    return {"open": len(found), "risk": sum(f["risk"] for f in found), "bill": MONTHLY_BILL - saved}


def judge_cut(cut_id: str, estate: dict, season: str) -> dict:
    cut = CUTS.get(cut_id)
    if cut is None:
        raise PlanError("unknown cut", 404)
    need = cut["needs_state"]
    if need and estate[need[0]][need[1]] != need[2]:
        return {"title": cut["title"], "allowed": False, "saves": 0, "adds_risk": 0,
                "reason": "There is no standby yet, so there is nothing to remove."}
    risk = risk_per_month(cut["journeys"], cut["incidents"], cut["hours"], season)
    allowed = risk < cut["saves"]
    verdict = "Allowed" if allowed else "Refused"
    reason = f"{verdict}: it saves ${cut['saves']:,} a month and adds ${risk:,} a month of booking risk."
    return {"title": cut["title"], "allowed": allowed, "saves": cut["saves"], "adds_risk": risk, "reason": reason}


def apply(estate: dict, fix_id: str) -> None:
    fix = BY_ID.get(fix_id)
    if fix is None:
        raise PlanError("unknown fix", 404)
    if not fix.broken(estate):
        raise PlanError("already fixed", 409)
    missing = [BY_ID[n].title for n in fix.needs if BY_ID[n].broken(estate)]
    if missing:
        raise PlanError(f"Do this first: {missing[0]}.", 409)
    for section, values in fix.repair.items():
        estate[section].update(values)
