"""Turns a free-text design proposal into typed changes: model first, code checks the result."""

from __future__ import annotations

import re

from . import llm
from .model import LEVERS, SCHEDULERS, SHARDS

CUES: dict[str, str] = {
    "idempotency_keys": r"idempoten|dedup|exactly[- ]once",
    "shard_key": r"shard(ing)? key|partition key|backfill",
    "cdc_outbox": r"outbox|change data capture|\bcdc\b|debezium",
    "connection_pooler": r"pooler|pgbouncer|connection pool|rds proxy",
    "batch_claim": r"batch(es|ed|ing)? claim|claim[^.]{0,20}in batches",
    "redis_dispatch": r"redis|elasticache",
    "clickhouse_history": r"clickhouse",
    "vitess_shards": r"vitess|shard (the|our) (job )?(database|db|postgres)|\bshards\b",
    "scheduler_partitions": r"(partition|split)[^.]{0,20}scheduler|scheduler[^.]{0,20}partition",
    "worker_autoscale": r"autoscal|keda|(more|add)[^.]{0,20}(workers|pods)",
    "sandbox_isolation": r"sandbox",
}
# A prerequisite unblocks a risky change, so a model may not credit one the text never mentions.
SAFETY = {n for lever in LEVERS.values() for n in lever.needs}
NEGATION = re.compile(r"\b(no|not|without|skip(ping)?|defer(ring)?|later|don't|won't)\b[^.,;]{0,30}$")

SYSTEM = (
    "You label an infrastructure proposal. Reply with only a comma-separated list of ids "
    "for the changes the text says will be done. Ids: " + ", ".join(LEVERS) + ". "
    "Reply none if there are none."
)


def by_rules(text: str) -> list[str]:
    low = text.lower()
    found = []
    for lever, cue in CUES.items():
        for m in re.finditer(cue, low):
            if not NEGATION.search(low[max(0, m.start() - 45) : m.start()]):
                found.append(lever)
                break
    return found


def counts(text: str) -> tuple[int, int]:
    low = text.lower()

    def pick(pattern: str, allowed: tuple[int, ...]) -> int:
        m = re.search(pattern, low)
        if not m:
            return 8
        return min(allowed, key=lambda a: abs(a - int(m.group(1))))

    return (
        pick(r"(\d+)[- ](?:vitess )?shards?\b", SHARDS),
        pick(r"(\d+)[- ](?:scheduler )?partitions?\b", SCHEDULERS),
    )


def read(text: str, use_llm: bool, visitor: str = "") -> dict:
    rules = by_rules(text)
    shards, schedulers = counts(text)
    out = {"levers": rules, "rules_levers": rules, "dropped": [], "shards": shards,
           "schedulers": schedulers, "source": "keyword rules", "model_reply": None}
    if not use_llm:
        return out
    try:
        reply = llm.chat(SYSTEM, text, visitor, max_tokens=60)
    except llm.LimitReached:
        out["source"] = "keyword rules (free model limit reached, try again later)"
        return out
    if reply is None:
        out["source"] = llm.source_label(None)
        return out
    out["model_reply"] = reply.text[:300]
    words = re.findall(r"[a-z_]+", reply.text.lower())
    named = [i for i in LEVERS if i in words]
    if not named and "none" not in words:
        out["source"] = llm.source_label(reply, used_fallback=True)
        return out
    out["dropped"] = [i for i in named if i in SAFETY and i not in rules]
    out["levers"] = [i for i in named if i not in out["dropped"]]
    out["source"] = llm.source_label(reply)
    return out
