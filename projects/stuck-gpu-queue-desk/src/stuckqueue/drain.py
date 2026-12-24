#!/usr/bin/env python3
"""Park the jobs in a RabbitMQ queue that nobody is waiting for any more.

This one file is both the script an on-call engineer runs and the code the desk rehearses with.
It needs Python 3.11 and, for a real broker, `pip install "pika<2"`.

The order is fixed: hold everything, decide, copy a dead job to the parking queue, wait for the
broker's confirmation, and only then acknowledge the original. A kill between the last two steps
leaves a second copy in the parking queue and loses nothing. Live jobs are given back, not sent again.

One exception. A quorum queue on RabbitMQ 4.0 to 4.2 deletes a message that was given back more than
20 times. A live job that comes near that limit is sent again, confirmed, and only then acknowledged,
which starts its count at zero. A kill between those two steps leaves a second copy in the queue. The
next pass parks it, unless a worker has taken it first.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections import Counter, deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass

HEADERS = {
    "key": "x-job-key",
    "attempt": "x-attempt",
    "deadline": "x-deadline",
    "model": "x-model",
    "reply": "x-reply",
}
REASONS = {
    "caller_gone": "The caller has already hung up",
    "too_late": "The caller hangs up before a GPU could finish, or before the next pass",
    "copy": "Second copy of a job that is still live",
}


COUNT = "x-delivery-count"


class Killed(RuntimeError):
    """The drain process died on purpose, for a rehearsal or a test."""


@dataclass(slots=True)
class Message:
    key: str | None
    attempt: int
    model: str
    reply: str
    deadline: float | None
    published: float | None
    id: str | None
    returns: int = 0


def number(value: object) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        out = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return out if math.isfinite(out) else None


def epoch(value: object) -> float | None:
    out = number(value)
    if out is None or out <= 0:
        return None
    return out / 1000 if out > 1e11 else out


def read_message(headers: dict | None, published: object, message_id: object) -> Message:
    h = headers or {}
    key = h.get(HEADERS["key"]) or message_id
    return Message(
        key=str(key) if key else None,
        attempt=max(1, int(number(h.get(HEADERS["attempt"])) or 1)),
        model=str(h.get(HEADERS["model"]) or "unknown"),
        reply=str(h.get(HEADERS["reply"]) or "unknown"),
        deadline=epoch(h.get(HEADERS["deadline"])),
        published=epoch(published),
        id=str(message_id) if message_id else None,
        returns=int(number(h.get(COUNT)) or 0),
    )


def deadline_of(m: Message, timeouts: dict[str, float]) -> float | None:
    if m.deadline is not None:
        return m.deadline
    if m.published is not None and m.reply in timeouts:
        return m.published + timeouts[m.reply]
    return None


def classify(
    messages: Iterable[Message],
    now: float,
    typical: dict[str, float],
    timeouts: dict[str, float],
    margin: float = 0.0,
) -> list[str | None]:
    """One reason per message, or None to keep it. A job with no readable deadline is kept.

    `margin` is the time to the next pass. A job that dies before then would reach a GPU dead.
    """
    out: list[str | None] = []
    live: set[str] = set()
    for m in messages:
        deadline = deadline_of(m, timeouts)
        reason = None
        if deadline is not None and deadline <= now:
            reason = "caller_gone"
        elif deadline is not None and deadline - now < typical.get(m.model, 0.0) + margin:
            reason = "too_late"
        elif m.key and m.key in live:
            reason = "copy"
        elif m.key:
            live.add(m.key)
        out.append(reason)
    return out


def run(
    broker,
    clock: Callable[[], float],
    typical: dict[str, float],
    timeouts: dict[str, float],
    limit: int = 50_000,
    dry_run: bool = False,
    margin: float = 0.0,
    kill_after: int | None = None,
    delivery_limit: int = 20,
) -> dict:
    # Stopping at the starting depth matters: new jobs arrive while this runs.
    held = []
    for _ in range(min(limit, broker.depth())):
        item = broker.get()
        if item is None:
            break
        held.append(item)
    # A quorum queue returns jobs in a scrambled order after a dropped connection.
    if all(m.published is not None for _, m in held):
        held.sort(key=lambda item: item[1].published)
    verdicts = classify([m for _, m in held], clock(), typical, timeouts, margin)
    report = {
        "held": len(held),
        "parked": 0,
        "kept": sum(v is None for v in verdicts),
        "sent_again": 0,
        "reasons": dict(Counter(v for v in verdicts if v)),
        "unreadable": sum(deadline_of(m, timeouts) is None for _, m in held),
    }
    if not dry_run:
        for (tag, _), reason in zip(held, verdicts, strict=True):
            if reason is None:
                continue
            broker.park(tag, reason)
            if kill_after is not None and report["parked"] + 1 >= kill_after:
                raise Killed(f"killed after parking {kill_after} jobs, before the last one was acknowledged")
            broker.ack(tag)
            report["parked"] += 1
    # The last quarter of the limit is left for workers that crash and for kills of this script.
    most_returns = delivery_limit * 3 // 4 if delivery_limit > 0 else math.inf
    give_back = [(tag, m) for (tag, m), reason in zip(held, verdicts, strict=True) if dry_run or reason is None]
    for tag, m in give_back:
        if m.returns >= most_returns:
            broker.restore(tag)
            broker.ack(tag)
            report["sent_again"] += 1
    for tag, m in give_back:
        if m.returns < most_returns:
            broker.release(tag)
    return report


def undo(broker) -> dict:
    """Move every parked job back to the main queue, once per message id."""
    seen: set[str] = set()
    report = {"restored": 0, "copies_dropped": 0}
    for _ in range(broker.parked_depth()):
        item = broker.get_parked()
        if item is None:
            break
        tag, m = item
        if m.id and m.id in seen:
            report["copies_dropped"] += 1
        else:
            broker.restore(tag)
            report["restored"] += 1
            if m.id:
                seen.add(m.id)
        broker.ack(tag)
    return report


class MemoryBroker:
    """The parts of RabbitMQ the drain relies on: held messages come back in order if the connection drops."""

    def __init__(self, messages: Iterable[tuple[dict, object, object]]):
        self.queue = deque(messages)
        self.parked: deque = deque()
        self.held: dict[int, tuple[deque, tuple]] = {}
        self.next_tag = 0
        self.returned: list[tuple[deque, tuple]] = []

    def depth(self) -> int:
        return len(self.queue)

    def parked_depth(self) -> int:
        return len(self.parked)

    def _get(self, source: deque):
        if not source:
            return None
        raw = source.popleft()
        self.next_tag += 1
        self.held[self.next_tag] = (source, raw)
        return self.next_tag, read_message(*raw)

    def get(self):
        return self._get(self.queue)

    def get_parked(self):
        return self._get(self.parked)

    def park(self, tag: int, reason: str) -> None:
        self.parked.append(self.held[tag][1])

    def restore(self, tag: int) -> None:
        headers, published, message_id = self.held[tag][1]
        self.queue.append(({k: v for k, v in headers.items() if k != COUNT}, published, message_id))

    def ack(self, tag: int) -> None:
        del self.held[tag]

    def release(self, tag: int) -> None:
        self.returned.append(self.held.pop(tag))
        if not self.held:
            self._give_back()

    def drop_connection(self) -> None:
        self.returned += [self.held.pop(tag) for tag in sorted(self.held)]
        self._give_back()

    def _give_back(self) -> None:
        # Held jobs are the oldest ones, so they go back in front of whatever arrived since.
        for source, raw in reversed(self.returned):
            source.appendleft(raw)
        self.returned = []

    def queue_ids(self) -> list[str]:
        return [raw[2] for raw in self.queue]

    def parked_ids(self) -> list[str]:
        return [raw[2] for raw in self.parked]


class RabbitBroker:
    def __init__(self, url: str, queue: str, park_queue: str):
        import pika

        self.pika = pika
        self.queue, self.park_queue = queue, park_queue
        self.connection = pika.BlockingConnection(pika.URLParameters(url))
        self.channel = self.connection.channel()
        self.channel.queue_declare(park_queue, durable=True)
        self.channel.confirm_delivery()
        self.held: dict[int, tuple] = {}

    def _depth(self, name: str) -> int:
        return self.channel.queue_declare(name, passive=True).method.message_count

    def depth(self) -> int:
        return self._depth(self.queue)

    def parked_depth(self) -> int:
        return self._depth(self.park_queue)

    def _get(self, name: str):
        method, properties, body = self.channel.basic_get(name, auto_ack=False)
        if method is None:
            return None
        self.held[method.delivery_tag] = (properties, body)
        stamp = properties.timestamp
        published = stamp.timestamp() if hasattr(stamp, "timestamp") else stamp
        return method.delivery_tag, read_message(properties.headers, published, properties.message_id)

    def get(self):
        return self._get(self.queue)

    def get_parked(self):
        return self._get(self.park_queue)

    def _publish(self, name: str, properties, body: bytes) -> None:
        # With confirms on, an unroutable or refused message raises here, before the original is acknowledged.
        properties.delivery_mode = 2
        # The broker counts a new message from zero, but keeps an old count that arrives as a header.
        properties.headers = {k: v for k, v in (properties.headers or {}).items() if k != COUNT}
        self.channel.basic_publish("", name, body, properties, mandatory=True)

    def park(self, tag: int, reason: str) -> None:
        properties, body = self.held[tag]
        # A time-to-live left on the message would delete it from the parking queue.
        properties.expiration = None
        properties.headers = {**(properties.headers or {}), "x-parked-reason": reason}
        self._publish(self.park_queue, properties, body)

    def restore(self, tag: int) -> None:
        properties, body = self.held[tag]
        properties.headers = {k: v for k, v in (properties.headers or {}).items() if k != "x-parked-reason"}
        self._publish(self.queue, properties, body)

    def ack(self, tag: int) -> None:
        self.channel.basic_ack(tag)
        del self.held[tag]

    def release(self, tag: int) -> None:
        self.channel.basic_nack(tag, requeue=True)
        # A quorum queue scrambles jobs given back in a burst; one round trip each keeps their order.
        self._depth(self.queue)
        del self.held[tag]

    def sleep(self, seconds: float) -> None:
        # Not time.sleep: the connection has to keep answering heartbeats.
        self.connection.sleep(seconds)

    def close(self) -> None:
        self.connection.close()


def pairs(text: str) -> dict[str, float]:
    out = {}
    for part in filter(None, text.split(",")):
        name, _, value = part.partition("=")
        seconds = number(value)
        if not name or seconds is None or seconds < 0:
            raise argparse.ArgumentTypeError(f"expected name=seconds, got {part!r}")
        out[name] = seconds
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--amqp-url", required=True)
    p.add_argument("--queue", required=True)
    p.add_argument("--park", required=True, help="durable queue for the dead jobs, declared if missing")
    p.add_argument("--typical", type=pairs, default={}, help="GPU seconds per model, for example image=3,video=30")
    p.add_argument("--timeout", type=pairs, default={}, help="caller patience when a job has no deadline header")
    p.add_argument("--every", type=float, help="repeat every so many seconds until stopped")
    p.add_argument("--limit", type=int, default=50_000, help="most jobs held in one pass")
    p.add_argument("--delivery-limit", type=int, default=20, help="the queue's delivery limit, 0 if it has none")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="count, then give every job back")
    mode.add_argument("--undo", action="store_true", help="move the parked jobs back")
    a = p.parse_args(argv)
    if a.queue == a.park:
        p.error("--queue and --park must differ")
    if a.every is not None and (a.every <= 0 or a.undo or a.dry_run):
        p.error("--every needs a positive number, and neither --undo nor --dry-run")
    broker = RabbitBroker(a.amqp_url, a.queue, a.park)
    try:
        while True:
            started = time.monotonic()
            if a.undo:
                report = undo(broker)
            else:
                report = run(
                    broker,
                    time.time,
                    a.typical,
                    a.timeout,
                    limit=a.limit,
                    dry_run=a.dry_run,
                    margin=a.every or 0.0,
                    delivery_limit=a.delivery_limit,
                )
            print(json.dumps(report), flush=True)
            if a.every is None:
                return 0
            broker.sleep(max(1.0, a.every - (time.monotonic() - started)))
    except KeyboardInterrupt:
        return 0
    finally:
        broker.close()


if __name__ == "__main__":
    sys.exit(main())
