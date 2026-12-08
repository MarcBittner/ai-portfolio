"""Deterministic synthetic pipeline observations, one dict per batch of events seen
at one stage of an ingestion pipeline.

Each scenario is a 60-minute window: minutes 0-39 are the baseline, 40-59 the
incident window the alert fired on. A fault is injected into exactly one value of
one dimension (the stored ground truth), with confounders left random.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

BASE_END = 2400
WINDOW_END = 3600
STAGES = ("collector", "kafka", "stream-proc", "druid-ingest", "mongo-sink", "airflow-rollup")
STAGE_WEIGHTS = (4, 4, 4, 4, 4, 2)
STAGE_LAG_MS = {"collector": 60, "kafka": 300, "stream-proc": 800, "druid-ingest": 4000,
                "mongo-sink": 500, "airflow-rollup": 20000}
JOBS = {
    "collector": ("edge-collector",),
    "kafka": ("events-topic",),
    "stream-proc": ("sessionizer", "enricher"),
    "druid-ingest": ("supervisor-events",),
    "mongo-sink": ("sessions-sink", "experiments-sink"),
    "airflow-rollup": ("dag-daily-rollup", "dag-experiment-metrics"),
}
REGIONS = ("us-east-1", "us-west-2", "eu-west-1")
PARTITIONS = tuple(f"p-{i}" for i in range(1, 9))
DRUID_NODES = tuple(f"mm-{i}" for i in range(1, 7))
GOOD_SDK, BAD_SDK = "sdk-3.7.4", "sdk-3.8.1"
OLD_SDK = ("sdk-3.6.9", "sdk-3.7.0")
GOOD_REV, BAD_REV = "pulumi-r41", "pulumi-r42"
PROJECTS = 400
BACKFILL = "dag-backfill-sessions"


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    blurb: str
    alert_stage: str
    alert_signal: str
    cause: str
    dimension: str | None
    value: str | None
    action: str | None
    guided: bool


SCENARIOS: dict[str, Scenario] = {s.id: s for s in (
    Scenario("schema-regression", "Events dropped in the stream processor after an SDK release",
             "The stream-proc drop rate burned its SLO budget 10 minutes ago and the dead-letter "
             "topic is growing.",
             "stream-proc", "drop_rate", "bad_release", "producer_version", BAD_SDK,
             "pin_producer", True),
    Scenario("partition-skew", "Kafka consumer lag climbing on a busy topic",
             "p95 consumer lag on the events topic is over its freshness objective while "
             "nothing was deployed.",
             "kafka", "p95", "partition_skew", "partition", "p-5", "scale_consumers", False),
    Scenario("druid-saturation", "Dashboards going stale: Druid ingestion falling behind",
             "p95 time from Kafka to a queryable Druid segment is over its freshness objective.",
             "druid-ingest", "p95", "ingest_saturation", "druid_node", "mm-3",
             "rebalance_tasks", False),
    Scenario("noisy-project", "Collector throttling keeps paging on-call",
             "The collector drop rate paged on-call twice in an hour.",
             "collector", "drop_rate", "noisy_project", "project_id", "project-0042",
             "rate_limit_project", False),
    Scenario("pulumi-drift", "MongoDB sink writes slow on some workers",
             "p95 sink latency drifted up after an infrastructure change; no application "
             "release went out.",
             "mongo-sink", "p95", "infra_drift", "infra_rev", BAD_REV, "pulumi_reconcile", False),
    Scenario("backfill-replay", "Duplicate sessions in MongoDB after a backfill",
             "The mongo-sink duplicate rate is over its correctness objective and reports "
             "double-count sessions.",
             "mongo-sink", "dup_rate", "replay_duplicates", "job", BACKFILL, "pause_dag", True),
    Scenario("false-alarm", "p95 alert on the Airflow rollup",
             "p95 on airflow-rollup crossed its threshold for a short stretch.",
             "airflow-rollup", "p95", "false_alarm", None, None, None, True),
)}


def _project(rng: random.Random) -> str:
    n = rng.randint(1, 20) if rng.random() < 0.3 else rng.randint(1, PROJECTS)
    return f"project-{n:04d}"


def _base_event(rng: random.Random, ts: int, stage: str) -> dict:
    slow = rng.random() < 0.04
    lag = rng.lognormvariate(0, 0.35) * STAGE_LAG_MS[stage] * (3 if slow else 1)
    r = rng.random()
    return {
        "ts": ts,
        "stage": stage,
        "job": rng.choice(JOBS[stage]),
        "outcome": "dropped" if r < 0.006 else "duplicate" if r < 0.009 else "ok",
        "lag_ms": round(lag, 1),
        "region": rng.choices(REGIONS, weights=(5, 3, 2))[0],
        "partition": rng.choice(PARTITIONS),
        "druid_node": rng.choice(DRUID_NODES),
        "producer_version": rng.choices((GOOD_SDK, *OLD_SDK), weights=(7, 2, 1))[0],
        "infra_rev": GOOD_REV,
        "project_id": _project(rng),
        "trace_id": f"{rng.getrandbits(48):012x}",
    }


def _scale(e: dict, lo: float, hi: float, rng: random.Random) -> None:
    e["lag_ms"] = round(e["lag_ms"] * rng.uniform(lo, hi), 1)


def _fault(rng: random.Random, sc: Scenario, e: dict) -> None:
    s, st = sc.id, e["stage"]
    if s == "schema-regression" and st in ("collector", "kafka", "stream-proc"):
        if rng.random() < 0.4:
            e["producer_version"] = BAD_SDK
            if st == "stream-proc" and rng.random() < 0.42:
                e["outcome"] = "dropped"
                _scale(e, 1.6, 2.0, rng)
    elif s == "partition-skew" and st in ("kafka", "stream-proc") and e["partition"] == "p-5":
        _scale(e, 6, 10, rng)
    elif s == "druid-saturation" and st == "druid-ingest" and e["druid_node"] == "mm-3":
        _scale(e, 5, 9, rng)
    elif s == "noisy-project" and st == "collector":
        if rng.random() < 0.18:
            e["project_id"] = "project-0042"
            e["outcome"] = "dropped" if rng.random() < 0.9 else "ok"
            e["lag_ms"] = round(rng.uniform(2, 8), 1)
    elif s == "pulumi-drift" and st == "mongo-sink":
        if rng.random() < 0.3:
            e["infra_rev"] = BAD_REV
            _scale(e, 4, 7, rng)
    elif s == "backfill-replay" and st == "mongo-sink":
        if rng.random() < 0.3:
            e["job"] = BACKFILL
            e["outcome"] = "duplicate" if rng.random() < 0.6 else "ok"
    elif (s == "false-alarm" and st == "airflow-rollup"
          and e["ts"] > WINDOW_END - 90 and rng.random() < 0.5):
        _scale(e, 2.5, 2.5, rng)


def generate(scenario_id: str, seed: int = 0) -> list[dict]:
    sc = SCENARIOS[scenario_id]
    rng = random.Random(f"{scenario_id}:{seed}")
    events: list[dict] = []
    for ts in range(0, WINDOW_END, 2):
        for _ in range(rng.choice((1, 2, 2))):
            e = _base_event(rng, ts, rng.choices(STAGES, weights=STAGE_WEIGHTS)[0])
            if ts >= BASE_END:
                _fault(rng, sc, e)
            events.append(e)
    return events
