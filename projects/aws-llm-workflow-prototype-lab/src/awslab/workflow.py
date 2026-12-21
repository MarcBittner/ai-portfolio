"""The workflow: ingest -> parse -> score -> store -> analyse, in two modes.

`prototype` is what an analyst writes to test an idea: one loop, no guards.
`production` is the same stages with retries, idempotency keys and a dead-letter queue.
"""

import json
import re
import time

from awslab import data
from awslab.cloud import Cloud

PRIORITY = [
    (r"flood|unknown device|did not start|generator", 5),
    (r"dropping packets|latency doubled|drifted", 3),
    (r"chatter|false alarm|fan noise", 1),
]
LABELS = {0: "routine", 1: "low", 2: "low", 3: "watch", 5: "act now"}
MANUAL_MIN_PER_REPORT = 2.0  # assumption: a person reading and tagging one report
MAX_ATTEMPTS = 3


class Poison(Exception):
    pass


class Transient(Exception):
    pass


def score(text: str) -> int:
    for pat, p in PRIORITY:
        if re.search(pat, text, re.IGNORECASE):
            return p
    return 0


def handle(cloud: Cloud, r: dict, attempt: int):
    if r["text"] is None:
        raise Poison("empty text")
    if r["transient"] and attempt == 1:
        raise Transient("throttled")
    p = score(r["text"])
    label = LABELS.get(p, "watch")
    cloud.put_item({"id": r["id"], "site": r["site"], "priority": p, "label": label}, idem=f"{r['id']}")
    cloud.insert_row((r["id"], r["site"], p, label))


def run(mode: str) -> dict:
    if mode not in ("prototype", "production"):
        raise ValueError(mode)
    cloud, rows, t0 = Cloud(), data.reports(), time.perf_counter()
    cloud.put_object("incoming/week.json", json.dumps(rows).encode())
    done, retried, failed_at = 0, 0, None
    for r in rows:
        if mode == "prototype":
            try:
                handle(cloud, r, 1)
                done += 1
            except (Poison, Transient) as e:
                failed_at = {"id": r["id"], "error": str(e)}
                break
            continue
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                handle(cloud, r, attempt)
                done += 1
                retried += attempt > 1
                break
            except Transient:
                continue
            except Poison as e:
                cloud.send_message({"id": r["id"], "error": str(e)})
                break
    by_site = cloud.query(
        "select site, count(*) from reports where priority >= 5 group by site order by 2 desc, 1"
    )
    act = cloud.query("select count(*) from reports where priority >= 5")[0][0]
    return {
        "mode": mode,
        "total": len(rows),
        "stored": done,
        "retried": retried,
        "dead_lettered": len(cloud.dlq),
        "dead_letter_ids": [m["id"] for m in cloud.dlq],
        "stopped_at": failed_at,
        "act_now": act,
        "act_now_by_site": [{"site": s, "count": c} for s, c in by_site],
        "manual_minutes": round(done * MANUAL_MIN_PER_REPORT),
        "run_ms": round((time.perf_counter() - t0) * 1000, 1),
        "calls": dict(cloud.calls),
    }


STAGES = [
    ("S3", "Raw week lands as one object", "put_object"),
    ("Lambda", "Each report is parsed and scored by rule", "handler"),
    ("DynamoDB", "Result stored once per report id", "put_item"),
    ("Athena", "SQL over the scored rows", "query"),
    ("Bedrock", "A model words the briefing; code checks it", "converse"),
]


def prices(reports: int) -> dict:
    """Illustrative list-price arithmetic (assumed rates), not a quote."""
    lam = reports * 0.0000002 + reports * 0.128 * 0.2 * 0.0000166667
    ddb = reports * 1.25 / 1_000_000
    s3 = 0.0000054 * 1
    sqs = reports * 0.4 / 1_000_000
    return {
        "lambda": lam,
        "dynamodb": ddb,
        "s3": s3,
        "sqs": sqs,
        "total_per_run_usd": round(lam + ddb + s3 + sqs, 6),
    }
