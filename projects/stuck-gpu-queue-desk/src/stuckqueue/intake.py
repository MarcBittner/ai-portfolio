"""Reads the two files an on-call engineer can export: the queue dump and the job log."""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from statistics import median

from .drain import Message, epoch, number, read_message
from .sim import Pool, Stream

MAX_MESSAGES = 20_000
MAX_EVENTS = 60_000
WINDOW_S = 300.0


class BadInput(ValueError):
    """The visitor's file or number cannot be used. The text is shown to them."""


@dataclass
class Dump:
    raw: list[tuple[dict, object, object]]
    messages: list[Message]


@dataclass(slots=True)
class Event:
    ts: float
    done: bool
    key: str
    attempt: int
    model: str
    reply: str
    deadline: float | None
    gpu: str
    gpu_s: float


@dataclass
class History:
    now: float
    start: float
    pool: Pool
    minutes: list[dict] = field(default_factory=list)


def _rows(text: str, what: str) -> list:
    text = text.strip().lstrip("\ufeff")
    if not text:
        raise BadInput(f"The {what} is empty.")
    if text.startswith("["):
        try:
            rows = json.loads(text)
        except (json.JSONDecodeError, RecursionError) as e:
            raise BadInput(f"The {what} starts like a JSON list but does not parse: {e}.") from None
        return rows
    rows = []
    for n, line in enumerate(text.splitlines(), 1):
        if line.strip():
            try:
                rows.append(json.loads(line))
            except (json.JSONDecodeError, RecursionError):
                raise BadInput(f"Line {n} of the {what} is not JSON: {line.strip()[:60]!r}.") from None
    return rows


def read_dump(text: str) -> Dump:
    """Messages as the RabbitMQ management API returns them from /api/queues/{vhost}/{name}/get."""
    rows = _rows(text, "queue dump")
    if len(rows) > MAX_MESSAGES:
        raise BadInput(f"The queue dump holds {len(rows):,} messages. This page takes {MAX_MESSAGES:,}.")
    raw = []
    for n, row in enumerate(rows, 1):
        if not isinstance(row, dict) or "properties" not in row:
            raise BadInput(f"Message {n} of the queue dump has no properties. Export it with the management API.")
        # The management API writes an empty property set as [] and not {}.
        properties = row["properties"] if isinstance(row["properties"], dict) else {}
        headers = properties.get("headers")
        raw.append(
            (headers if isinstance(headers, dict) else {}, properties.get("timestamp"), properties.get("message_id"))
        )
    return Dump(raw, [read_message(*r) for r in raw])


def read_log(text: str) -> list[Event]:
    rows = _rows(text, "job log")
    if not rows:
        raise BadInput("The job log is empty.")
    if len(rows) > MAX_EVENTS:
        raise BadInput(
            f"The job log holds {len(rows):,} lines. This page takes {MAX_EVENTS:,}: send the last half hour."
        )
    out = []
    for n, r in enumerate(rows, 1):
        ts = epoch(r.get("ts")) if isinstance(r, dict) else None
        if ts is None or r.get("event") not in ("accepted", "done"):
            raise BadInput(f"Line {n} of the job log needs a ts in epoch seconds and an event, accepted or done.")
        done = r["event"] == "done"
        gpu_s = number(r.get("gpu_s"))
        if done and (gpu_s is None or gpu_s < 0):
            raise BadInput(f"Line {n} of the job log is a done event without a usable gpu_s.")
        if not r.get("key") or not r.get("model"):
            raise BadInput(f"Line {n} of the job log needs a key and a model.")
        reply = r.get("reply")
        if reply not in ("sync", "webhook"):
            raise BadInput(f"Line {n} of the job log needs a reply, sync or webhook.")
        out.append(
            Event(
                ts,
                done,
                str(r["key"]),
                max(1, int(number(r.get("attempt")) or 1)),
                str(r["model"]),
                reply,
                epoch(r.get("deadline")),
                str(r.get("gpu") or ""),
                gpu_s or 0.0,
            )
        )
    out.sort(key=lambda e: e.ts)
    if out[-1].ts - out[0].ts > 6 * 3600:
        raise BadInput("The job log covers more than six hours. Send the part around the incident.")
    return out


def history(events: list[Event], depth_now: int) -> History:
    now, first = events[-1].ts, events[0].ts
    window = min(WINDOW_S, max(60.0, now - first))
    recent = [e for e in events if e.ts > now - window]
    done = [e for e in events if e.done]
    if not done:
        raise BadInput("The job log has no done event, so the time a job takes on a GPU is unknown.")

    gpu_s: dict[str, list[float]] = defaultdict(list)
    for e in done:
        gpu_s[e.model].append(e.gpu_s)
    fresh = Counter((e.model, e.reply) for e in recent if not e.done and e.attempt == 1)
    pairs = sorted({(e.model, e.reply) for e in events})
    overall = sum(e.gpu_s for e in done) / len(done)
    streams = [
        Stream(m, r, fresh[(m, r)] / window, sum(gpu_s[m]) / len(gpu_s[m]) if gpu_s[m] else overall) for m, r in pairs
    ]
    patience = [e.deadline - e.ts for e in events if not e.done and e.reply == "sync" and e.deadline]
    hook_patience = [e.deadline - e.ts for e in events if not e.done and e.reply == "webhook" and e.deadline]
    pool = Pool(
        streams=streams,
        gpus=len({e.gpu for e in recent if e.done and e.gpu}),
        timeout_s=max(1.0, round(median(patience), 1)) if patience else 30.0,
        attempts=max((e.attempt for e in events if e.reply == "sync"), default=1),
        webhook_timeout_s=max(60.0, round(median(hook_patience))) if hook_patience else 3600.0,
    )
    return History(now, first, pool, _minutes(events, first, now, depth_now))


def _minutes(events: list[Event], first: float, now: float, depth_now: int) -> list[dict]:
    # Whole minutes counted back from now, so the last bar is complete.
    count = max(1, math.floor((now - first) / 60))
    base = now - count * 60
    rows = [
        {"t": base + (i + 1) * 60, "useful": 0.0, "late": 0.0, "accepted": 0, "done": 0, "gpus": set(), "fresh": 0}
        for i in range(count)
    ]
    for e in events:
        i = math.ceil((e.ts - base) / 60) - 1
        if i < 0:
            continue
        row = rows[min(i, count - 1)]
        if e.done:
            row["done"] += 1
            row["gpus"].add(e.gpu)
            row["useful" if e.deadline is None or e.ts <= e.deadline else "late"] += e.gpu_s / 60
        else:
            row["accepted"] += 1
            row["fresh"] += e.attempt == 1
    depth = depth_now
    for row in reversed(rows):
        row["depth"] = max(0, depth)
        depth -= row["accepted"] - row["done"]
        row["gpus"] = len(row["gpus"])
        row["useful"], row["late"] = round(row["useful"], 2), round(row["late"], 2)
    return rows
