"""Replay a day of hourly traffic through one pipeline setting.

Stages: SDK -> Kinesis Data Streams -> Firehose (buffer to S3 files) -> Snowpipe -> a scheduled
Snowflake task that merges raw events into modelled tables. Prices are illustrative list prices,
close to public us-east-1 and standard-edition rates; they are constants, not a quote."""

from __future__ import annotations

import math

from gamecost.pipelines import Pipeline, Setting

PRICE = {
    "shard_hour": 0.015,
    "put_per_million": 0.014,
    "on_demand_stream_hour": 0.04,
    "on_demand_per_gb": 0.08,
    "firehose_per_gb": 0.029,
    "s3_put_per_1000": 0.005,
    "snowpipe_credits_per_1000_files": 0.06,
    "snowpipe_credits_per_gb": 0.0037,
    "credit": 3.0,
}
CREDITS_PER_HOUR = {"XSMALL": 1, "SMALL": 2, "MEDIUM": 4, "LARGE": 8, "XLARGE": 16}
ROWS_PER_S = {"XSMALL": 20_000, "SMALL": 40_000, "MEDIUM": 80_000, "LARGE": 160_000,
              "XLARGE": 320_000}
SHARD_RECORDS_PER_S = 1000
AUTO_SUSPEND_S = 60
MERGE_OVERHEAD_S = 15
SNOWPIPE_LATENCY_MIN = 1.0
MIN_SAVING_PCT = 5.0


class Rejected(Exception):
    pass


def validate(p: Pipeline, s: Setting) -> None:
    if s.shards != "on_demand" and (not isinstance(s.shards, int) or not 1 <= s.shards <= 500):
        raise Rejected(f"shards must be 1-500 or on_demand, got {s.shards!r}")
    if not isinstance(s.flush_s, int) or not 60 <= s.flush_s <= 900:
        raise Rejected(f"Firehose buffer interval must be 60-900 s, got {s.flush_s!r}")
    if not isinstance(s.interval_min, int) or not 1 <= s.interval_min <= 60:
        raise Rejected(f"merge interval must be 1-60 minutes, got {s.interval_min!r}")
    if s.size not in CREDITS_PER_HOUR:
        raise Rejected(f"unknown warehouse size {s.size!r}")
    if not 0.0 <= s.debug_keep <= 1.0:
        raise Rejected(f"debug_keep must be between 0 and 1, got {s.debug_keep!r}")
    if s.debug_keep < 1.0 and not p.debug_sampling_ok:
        raise Rejected(f"{p.name} carries revenue events; sampling is not allowed on it")


def _p95(values: list[float], weights: list[float]) -> float:
    order = sorted(zip(values, weights, strict=True))
    total, run = sum(weights), 0.0
    for v, w in order:
        run += w
        if run >= 0.95 * total:
            return v
    return order[-1][0]


def replay(p: Pipeline, s: Setting) -> dict:
    validate(p, s)
    produced = p.hourly()
    cost = {"stream": 0.0, "firehose_s3": 0.0, "snowpipe": 0.0, "merge": 0.0}
    fresh, delivered_h, dropped_total, kept_total, billed_s = [], [], 0.0, 0.0, 0.0
    files_day = 0.0
    for ev in produced:
        kept = ev * (1 - p.debug_frac) + ev * p.debug_frac * s.debug_keep
        if s.shards == "on_demand":
            dropped = 0.0
            cost["stream"] += (PRICE["on_demand_stream_hour"]
                               + PRICE["on_demand_per_gb"] * kept * p.event_kb / 1e6)
        else:
            capacity = s.shards * SHARD_RECORDS_PER_S * 3600 / p.burst
            dropped = max(0.0, kept - capacity)
            cost["stream"] += (s.shards * PRICE["shard_hour"]
                               + PRICE["put_per_million"] * kept / 1e6)
        got = kept - dropped
        gb = got * p.event_kb / 1e6
        files = 3600 / s.flush_s * p.partitions
        files_day += files
        cost["firehose_s3"] += (PRICE["firehose_per_gb"] * gb
                                + PRICE["s3_put_per_1000"] * files / 1000)
        cost["snowpipe"] += PRICE["credit"] * (
            PRICE["snowpipe_credits_per_1000_files"] * files / 1000
            + PRICE["snowpipe_credits_per_gb"] * gb)
        runs = 60 / s.interval_min
        runtime = MERGE_OVERHEAD_S + got / runs / ROWS_PER_S[s.size]
        billed = min(3600.0, runs * max(60.0, runtime + AUTO_SUSPEND_S))
        billed_s += billed
        cost["merge"] += PRICE["credit"] * CREDITS_PER_HOUR[s.size] * billed / 3600
        cycle = max(s.interval_min * 60.0, runtime)
        fresh.append(s.flush_s / 60 + SNOWPIPE_LATENCY_MIN + cycle / 60 + runtime / 60)
        delivered_h.append(got)
        dropped_total += dropped
        kept_total += kept
    total = math.fsum(cost.values())
    return {
        "setting": s.as_dict(),
        "label": s.label(),
        "dollars_day": round(total, 2),
        "per_million": round(total / (p.events_per_day / 1e6), 4),
        "cost_by_stage": {k: round(v, 2) for k, v in cost.items()},
        "freshness_p95_min": round(_p95(fresh, delivered_h), 1),
        "freshness_max_min": round(max(fresh), 1),
        "freshness_by_hour": [round(f, 1) for f in fresh],
        "completeness": round(1 - dropped_total / kept_total, 6),
        "dropped": int(dropped_total),
        "files_day": int(files_day),
        "merge_billed_hours": round(billed_s / 3600, 1),
    }


def verify(p: Pipeline, s: Setting) -> dict:
    """Replay a proposal and raise Rejected unless it beats the current setting within the SLOs."""
    res = replay(p, s)
    base = replay(p, p.current)
    if res["completeness"] < p.completeness_slo:
        raise Rejected(f"drops {res['dropped']:,} events at peak: completeness "
                       f"{res['completeness']:.4%} is under the {p.completeness_slo:.2%} SLO")
    if res["freshness_p95_min"] > p.freshness_slo_min:
        raise Rejected(f"freshness p95 {res['freshness_p95_min']} min breaks the "
                       f"{p.freshness_slo_min:g} min SLO")
    saving = 100 * (1 - res["dollars_day"] / base["dollars_day"])
    if saving < MIN_SAVING_PCT:
        raise Rejected(f"saves {saving:.1f}%, under the {MIN_SAVING_PCT:g}% bar for a change")
    res["saving_pct"] = round(saving, 1)
    return res
