from __future__ import annotations

import math
from typing import Any

from channelhub import config, db


def percentile(values: list[int], pct: float) -> int:
    if not values:
        return 0
    ordered = sorted(values)
    rank = max(1, math.ceil(pct / 100 * len(ordered)))
    return ordered[rank - 1]


def slo_view(latencies: list[int], failed: int, threshold_ms: int, objective: float) -> dict[str, Any]:
    total = len(latencies) + failed
    slow = sum(1 for ms in latencies if ms > threshold_ms)
    bad = slow + failed
    allowed = total * (1 - objective / 100)
    sli = 100.0 if total == 0 else round((total - bad) / total * 100, 2)
    remaining = 100.0 if allowed == 0 else max(0.0, round((1 - bad / allowed) * 100, 1))
    return {
        "objective_pct": objective,
        "threshold_ms": threshold_ms,
        "events": total,
        "bad_events": bad,
        "sli_pct": sli,
        "error_budget_events": round(allowed, 2),
        "budget_remaining_pct": remaining,
        "meeting_objective": sli >= objective,
    }


def queue_view(sid: str) -> dict[str, Any]:
    with db.pool().connection() as conn:
        depth = conn.execute(
            "SELECT count(*) AS n FROM jobs WHERE sid=%s AND status IN ('queued','running')",
            (sid,),
        ).fetchone()["n"]
        done = conn.execute(
            "SELECT latency_ms FROM jobs WHERE sid=%s AND status='done'", (sid,)
        ).fetchall()
        failed = conn.execute(
            "SELECT count(*) AS n FROM jobs WHERE sid=%s AND status='failed'", (sid,)
        ).fetchone()["n"]
        listing_errors = conn.execute(
            "SELECT count(*) AS n FROM listings WHERE sid=%s AND status='error'", (sid,)
        ).fetchone()["n"]
        listing_counts = conn.execute(
            """SELECT count(*) AS total, count(*) FILTER (WHERE status='live') AS live
               FROM listings WHERE sid=%s""",
            (sid,),
        ).fetchone()
        waits = conn.execute(
            "SELECT coalesce(sum(rate_waits), 0) AS n FROM jobs WHERE sid=%s", (sid,)
        ).fetchone()["n"]
        recent = conn.execute(
            """SELECT id, sku, channel, status, attempts, rate_waits, latency_ms
               FROM jobs WHERE sid=%s AND NOT seeded ORDER BY id DESC LIMIT 25""",
            (sid,),
        ).fetchall()
    lat = [r["latency_ms"] for r in done if r["latency_ms"] is not None]
    return {
        "depth": int(depth),
        "published": len(lat),
        "listing_errors": int(listing_errors),
        "listings_live": int(listing_counts["live"]),
        "listings_total": int(listing_counts["total"]),
        "rate_limit_waits": int(waits),
        "latency_p50_ms": percentile(lat, 50),
        "latency_p95_ms": percentile(lat, 95),
        "slo": slo_view(
            lat, int(failed), config.PUBLISH_SLO_MS, config.PUBLISH_SLO_OBJECTIVE
        ),
        "recent": recent,
    }
