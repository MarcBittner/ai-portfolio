"""Every number and every verdict in the report is computed here, never by the model."""

from __future__ import annotations

from .world import COMMITMENTS, MONTH_MIN, PROBE_REGIONS

QUORUM = 2


def classify(event: dict) -> tuple[bool, str]:
    seen = len(event["failing_probes"])
    if event["announced_maintenance"]:
        return False, "announced maintenance window, excluded by the agreement"
    if seen < QUORUM:
        return False, f"seen from {seen} of {len(PROBE_REGIONS)} probe regions; downtime needs {QUORUM}"
    return True, f"seen from {seen} of {len(PROBE_REGIONS)} probe regions"


def availability(events: list[dict]) -> dict:
    rows = []
    down = 0
    for event in events:
        counted, why = classify(event)
        down += event["minutes"] if counted else 0
        rows.append({**event, "counted": counted, "why": why})
    allowed = MONTH_MIN * (100 - COMMITMENTS["availability_pct"]) / 100
    return {
        "events": rows,
        "downtime_min": down,
        "allowed_min": round(allowed, 1),
        "budget_left_min": round(allowed - down, 1),
        # Truncated, not rounded, so a miss can never display as the target.
        "pct": int((MONTH_MIN - down) * 100000 / MONTH_MIN) / 1000,
    }


def _line(name: str, target: str, measured: str, status: str, next_step: str = "") -> dict:
    return {"name": name, "target": target, "measured": measured, "status": status, "next": next_step if status != "met" else ""}


def scorecard(month: dict) -> dict:
    avail = availability(month["events"])
    lines = [_line(
        "Availability", f"{COMMITMENTS['availability_pct']}%", f"{avail['pct']}%",
        "met" if avail["downtime_min"] <= avail["allowed_min"] else "missed",
        "Review each counted outage and fix the slowest part of the failover.")]

    latency = []
    for op, limit in COMMITMENTS["latency_p95_ms"].items():
        p50, p95, p99 = month["latency"][op]
        latency.append({"operation": op, "p50": p50, "p95": p95, "p99": p99, "limit_p95": limit})
        lines.append(_line(
            f"Latency: {op}", f"P95 {limit} ms", f"P95 {p95} ms", "met" if p95 <= limit else "missed",
            f"Read the query plan for {op}, then index or rewrite it and watch connection pool waits."))

    restore = month["restore"]
    stale = restore["age_days"] > COMMITMENTS["restore_test_max_age_days"]
    unproven = []
    if stale:
        unproven.append(f"last test was {restore['age_days']} days ago")
    if not restore["data_checked"]:
        unproven.append("restored data was not checked")
    for name, key, value in (("Recovery time (RTO)", "rto_min", restore["restore_took_min"]),
                             ("Data loss window (RPO)", "rpo_min", restore["last_recoverable_min_before"])):
        limit = COMMITMENTS[key]
        if value > limit:
            status, measured = "missed", f"{value} min"
        elif unproven:
            status, measured = "not proven", f"{value} min, but " + " and ".join(unproven)
        else:
            status, measured = "met", f"{value} min"
        lines.append(_line(name, f"{limit} min", measured, status,
                           "Run a restore test this week and check row counts and checksums on the restored copy."))

    lag = month["pipeline_worst_lag_min"]
    lines.append(_line(
        "Data pipeline freshness", f"{COMMITMENTS['freshness_min']} min", f"worst {lag} min",
        "met" if lag <= COMMITMENTS["freshness_min"] else "missed",
        "Alert on lag before it reaches the limit and find the task that held the run."))

    return {"lines": lines, "availability": avail, "latency": latency,
            "missed": [x["name"] for x in lines if x["status"] == "missed"],
            "not_proven": [x["name"] for x in lines if x["status"] == "not proven"]}


def facts(month: dict) -> dict:
    card = scorecard(month)
    return {
        "month": month["title"],
        "availability": {"measured_pct": card["availability"]["pct"], "target_pct": COMMITMENTS["availability_pct"],
                         "downtime_min": card["availability"]["downtime_min"],
                         "allowed_min": card["availability"]["allowed_min"]},
        "outages_counted": [e["what"] for e in card["availability"]["events"] if e["counted"]],
        "commitments_total": len(card["lines"]),
        "commitments_met": sum(x["status"] == "met" for x in card["lines"]),
        "missed": [{k: x[k] for k in ("name", "target", "measured")} for x in card["lines"] if x["status"] == "missed"],
        "not_proven": [{k: x[k] for k in ("name", "target", "measured")} for x in card["lines"] if x["status"] == "not proven"],
    }
