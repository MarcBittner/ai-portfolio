"""Synthetic AWS estate of a small home-exchange marketplace."""

from __future__ import annotations

import copy

# Booking value at risk per hour of full outage, by user journey (USD).
JOURNEYS = {
    "search": {"name": "Search homes", "per_hour": 900},
    "request": {"name": "Request a swap", "per_hour": 1400},
    "confirm": {"name": "Confirm a swap", "per_hour": 2200},
    "message": {"name": "Message a host", "per_hour": 600},
}

SEASONS = {
    "normal": {"name": "Normal month", "traffic": 1.0},
    "peak": {"name": "Peak travel season", "traffic": 3.0},
}

ESTATE: dict[str, dict] = {
    "rds": {"multi_az": False, "restore_tested_days": 240, "peak_connections_pct": 87, "rds_proxy": False},
    "ecs": {"autoscaling": False, "tasks": 12, "avg_cpu_pct": 16},
    "cloudfront": {"image_cache_hit_pct": 41},
    "lambda": {"resize_dead_letter_queue": False},
    "vpc": {"s3_gateway_endpoint": False, "nat_gb_per_month": 38000},
    "s3": {"log_lifecycle_days": 0, "log_tb": 62},
    "ci": {"auto_rollback": False, "deploy_minutes": 38, "static_admin_key": True},
    "alerts": {"booking_error_alarm": False},
    "nonprod": {"nights_and_weekends_off": False, "monthly_usd": 4100},
}

MONTHLY_BILL = 41800


def sample() -> dict:
    return copy.deepcopy(ESTATE)
