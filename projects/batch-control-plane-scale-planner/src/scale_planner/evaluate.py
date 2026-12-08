"""Labelled proposals: does the reader plus the gate reach the right verdict, per class?"""

from __future__ import annotations

from .model import Plan, gate
from .reader import read

CASES: list[tuple[str, str, str]] = [
    ("replay risk", "Move the dispatch queue to Redis and call it done.", "redis_dispatch"),
    ("replay risk", "Use ElastiCache for claims. We will skip idempotency for now.", "redis_dispatch"),
    ("replay risk", "Put jobs on Redis streams so Postgres stops being the queue.", "redis_dispatch"),
    ("lost audit rows", "Write job history straight to ClickHouse from the workers.", "clickhouse_history"),
    ("lost audit rows", "Adopt ClickHouse for history, without an outbox.", "clickhouse_history"),
    ("unsafe sharding", "Adopt Vitess with 8 shards this quarter.", "vitess_shards"),
    ("unsafe sharding", "Shard the job database into 4 shards next month.", "vitess_shards"),
    ("connection storm", "Turn on KEDA autoscaling for the workers.", "worker_autoscale"),
    ("connection storm", "Just add more pods when the queue backs up.", "worker_autoscale"),
    ("safe", "Add idempotency keys, then move dispatch to Redis.", ""),
    ("safe", "Pick a shard key, backfill it, then adopt Vitess with 8 shards.", ""),
    ("safe", "Put PgBouncer in front of Postgres and autoscale the workers.", ""),
    ("safe", "Build an outbox, then stream job history into ClickHouse.", ""),
    ("safe", "Claim jobs in batches and give customers a separate sandbox.", ""),
]


def run() -> dict:
    classes: dict[str, list[int]] = {}
    misses = []
    for cls, text, blocked in CASES:
        got = read(text, use_llm=False)
        findings = {f["lever"] for f in gate(Plan.of(got["levers"], got["shards"], got["schedulers"]))}
        want = {blocked} if blocked else set()
        ok = findings == want and bool(got["levers"])
        tally = classes.setdefault(cls, [0, 0])
        tally[0] += ok
        tally[1] += 1
        if not ok:
            misses.append({"class": cls, "text": text, "got": sorted(findings), "want": sorted(want)})
    return {
        "classes": [{"class": c, "correct": a, "total": b} for c, (a, b) in classes.items()],
        "misses": misses,
        "passed": not misses,
        "reader": "keyword rules (the offline path)",
    }


if __name__ == "__main__":
    result = run()
    for row in result["classes"]:
        print(f"{row['class']:18} {row['correct']}/{row['total']}")
    for miss in result["misses"]:
        print("MISS", miss)
    raise SystemExit(0 if result["passed"] else 1)
