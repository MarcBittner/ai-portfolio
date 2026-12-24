"""Event-by-event model of one GPU pool behind one first-in-first-out queue, with callers who time out and retry."""

from __future__ import annotations

import heapq
import random
from collections import deque
from dataclasses import dataclass, field

from .drain import Message, deadline_of


@dataclass(frozen=True)
class Stream:
    model: str
    reply: str
    rate: float
    gpu_s: float


@dataclass
class Pool:
    streams: list[Stream]
    gpus: int
    timeout_s: float
    attempts: int
    backoff_s: float = 2.0
    webhook_timeout_s: float = 3600.0

    def typical(self) -> dict[str, float]:
        return {s.model: s.gpu_s for s in self.streams}

    def timeouts(self) -> dict[str, float]:
        return {"sync": self.timeout_s, "webhook": self.webhook_timeout_s}


@dataclass(frozen=True)
class Levers:
    park: bool = False
    park_every_s: float | None = None
    purge: bool = False
    queue_ttl_s: float | None = None
    retry_cap: float | None = None
    refuse: float = 0.0
    add_gpus: int = 0
    ready_s: float = 300.0


@dataclass(slots=True)
class Caller:
    minute: int
    sync: bool
    fresh: bool
    state: str = "waiting"


@dataclass(slots=True)
class Job:
    key: str
    attempt: int
    model: str
    sync: bool
    published: float
    deadline: float
    gpu_s: float
    caller: Caller


@dataclass
class Outcome:
    served: list[int]
    asked: list[int]
    refused: int
    failed: int
    webhook_lost: int
    late_gpu_min: float
    depth: list[int]
    recovered_min: int | None = None
    events: list[dict] = field(default_factory=list)
    left: list[Job] = field(default_factory=list)


def recovery_minute(served: list[int], asked: list[int], depth: list[int], gpus: int) -> int | None:
    """First minute from which 95% of admitted callers are served for the rest of the run, at least five minutes.

    With no callers on the line it is the first minute from which the queue stays shorter than the pool.
    """
    best = None
    if sum(asked) == 0:
        for m in range(len(depth) - 1, -1, -1):
            if depth[m] >= max(1, gpus):
                break
            best = m
        return best
    ok = total = 0
    for m in range(len(asked) - 1, -1, -1):
        if asked[m] and served[m] < 0.9 * asked[m]:
            break
        ok, total = ok + served[m], total + asked[m]
        if total == 0 or ok >= 0.95 * total:
            best = m
    return best if best is not None and best <= len(asked) - 5 else None


def simulate(
    pool: Pool,
    levers: Levers = Levers(),  # noqa: B008 - frozen
    queue: list[tuple[Message, str | None]] | None = None,
    start: float = 0.0,
    minutes: int = 30,
    seed: int = 7,
    capacity: list[tuple[float, int]] | None = None,
    rates: list[tuple[float, dict[str, float]]] | None = None,
    record: bool = False,
    running: bool = True,
) -> Outcome:
    """`queue` holds each message with the drain's verdict. `capacity` and `rates` change the pool over time."""
    rng = random.Random(seed)
    horizon = start + minutes * 60
    # Callers who arrive in the last minute still need time to use up their attempts.
    end = horizon if record else horizon + pool.attempts * (pool.timeout_s + pool.backoff_s)
    typical = pool.typical()
    out = Outcome([0] * minutes, [0] * minutes, 0, 0, 0, 0.0, [0] * minutes)
    heap: list[tuple] = []
    seq = 0

    def at(t: float, kind: str, data=None) -> None:
        nonlocal seq
        seq += 1
        heapq.heappush(heap, (t, seq, kind, data))

    line: deque[Job] = deque()
    callers: list[Caller] = []
    names = {i: f"gpu-{i:02d}" for i in range(4096)}
    idle: deque[int] = deque()
    online: set[int] = set(range(pool.gpus))
    busy: dict[int, tuple[Job, int]] = {}
    ticket = 0
    budget = 0.0
    refused_carry = 0.0

    timeouts = pool.timeouts()
    waiting: dict[str, Caller] = {}
    for m, verdict in queue or []:
        deadline = deadline_of(m, timeouts)
        # Without a deadline or a reply mode the job is treated like the paid kind: kept, and counted if lost.
        sync = m.reply == "sync"
        if deadline is None:
            deadline = start + timeouts["webhook"]
        key = m.key or f"anonymous-{id(m)}"
        gone = verdict == "caller_gone"
        if key not in waiting:
            waiting[key] = Caller(-1, sync, False, "gone" if gone else "waiting")
            callers.append(waiting[key])
        elif not gone and waiting[key].state == "gone":
            waiting[key].state = "waiting"
        caller = waiting[key]
        gpu_s = typical.get(m.model) or 1.0
        job = Job(key, m.attempt, m.model, sync, m.published or start, deadline, gpu_s, caller)
        if sync and not gone:
            at(deadline, "timeout", job)
        elif sync and verdict == "caller_gone" and m.attempt < pool.attempts and start < deadline + pool.backoff_s:
            # Between two attempts: this caller has left the old job but is about to send the next one.
            caller.state = "waiting"
            at(deadline + pool.backoff_s, "retry", job)
        if levers.purge or ((levers.park or levers.park_every_s) and verdict):
            if not sync and verdict is None:
                caller.state = "lost"
            continue
        line.append(job)

    for g in sorted(online):
        # At the snapshot every GPU is part way through some job.
        if running and (queue or not record):
            mean = max(typical.values(), default=1.0)
            at(start + rng.random() * mean, "free", g)
        else:
            idle.append(g)

    at(start, "begin")
    current = {(s.model, s.reply): s.rate for s in pool.streams}

    def next_arrival(t: float, s: Stream) -> None:
        rate = current[(s.model, s.reply)]
        if rate > 0:
            at(t + rng.expovariate(rate), "arrive", (s, rate))

    for s in pool.streams:
        next_arrival(start, s)
    for t, n in capacity or []:
        at(t, "capacity", n)
    for t, r in rates or []:
        at(t, "rates", r)
    if levers.add_gpus:
        at(start + levers.ready_s, "capacity", pool.gpus + levers.add_gpus)
    if levers.park_every_s:
        at(start + levers.park_every_s, "sweep")
    for minute in range(minutes):
        at(start + minute * 60 + 59.999, "sample", minute)

    count = 0

    def publish(t: float, s_model: str, sync: bool, key: str, attempt: int, caller: Caller) -> None:
        mean = typical[s_model]
        patience = pool.timeout_s if sync else pool.webhook_timeout_s
        job = Job(key, attempt, s_model, sync, t, t + patience, mean * rng.uniform(0.85, 1.15), caller)
        line.append(job)
        if sync:
            at(job.deadline, "timeout", job)
        if record:
            out.events.append(event(t, "accepted", job))

    while heap:
        t, _, kind, data = heapq.heappop(heap)
        if t > end:
            break
        if kind == "arrive":
            s, rate_then = data
            if t > horizon or current[(s.model, s.reply)] != rate_then:
                continue
            next_arrival(t, s)
            sync = s.reply == "sync"
            minute = min(minutes - 1, int((t - start) // 60))
            if sync:
                refused_carry += levers.refuse
                if refused_carry >= 1:
                    refused_carry -= 1
                    out.refused += 1
                    continue
                budget = min(budget + (levers.retry_cap or 0.0), 50.0)
            count += 1
            caller = Caller(minute, sync, True)
            callers.append(caller)
            publish(t, s.model, sync, f"{s.model[:3]}-{count:06d}", 1, caller)
        elif kind == "timeout":
            job = data
            if job.caller.state != "waiting":
                continue
            if job.attempt >= pool.attempts or (levers.retry_cap is not None and budget < 1):
                job.caller.state = "failed"
            else:
                budget -= 1
                at(t + pool.backoff_s, "retry", job)
        elif kind == "retry" and data.caller.state == "waiting":
            publish(t, data.model, True, data.key, data.attempt + 1, data.caller)
        elif kind == "free":
            if data in online and data not in busy:
                idle.append(data)
        elif kind == "done":
            gpu, number = data
            if gpu not in busy or busy[gpu][1] != number:
                continue
            job = busy.pop(gpu)[0]
            idle.append(gpu)
            useful = t <= job.deadline and job.caller.state == "waiting"
            if useful:
                job.caller.state = "served"
            else:
                out.late_gpu_min += job.gpu_s / 60
                if not job.sync and job.caller.state == "waiting":
                    job.caller.state = "lost"
            if record:
                out.events.append(event(t, "done", job, names[gpu], t - job.gpu_s - job.published))
        elif kind == "capacity":
            wanted = set(range(data))
            for gpu in sorted(online - wanted):
                online.discard(gpu)
                if gpu in idle:
                    idle.remove(gpu)
                if gpu in busy:
                    line.appendleft(busy.pop(gpu)[0])
            for gpu in sorted(wanted - online):
                online.add(gpu)
                idle.append(gpu)
        elif kind == "rates":
            for s in pool.streams:
                if s.model in data and data[s.model] != current[(s.model, s.reply)]:
                    current[(s.model, s.reply)] = data[s.model]
                    next_arrival(t, s)
        elif kind == "sweep":
            at(t + levers.park_every_s, "sweep")
            keep: deque[Job] = deque()
            for job in line:
                if job.deadline - t >= typical.get(job.model, 0.0) + levers.park_every_s:
                    keep.append(job)
                elif not job.sync and job.caller.state == "waiting":
                    job.caller.state = "lost"
            line = keep
        elif kind == "sample":
            out.depth[data] = len(line)

        while idle and line:
            job = line.popleft()
            if levers.queue_ttl_s is not None and t - job.published > levers.queue_ttl_s:
                if not job.sync and job.caller.state == "waiting":
                    job.caller.state = "lost"
                continue
            gpu = idle.popleft()
            ticket += 1
            busy[gpu] = (job, ticket)
            at(t + job.gpu_s, "done", (gpu, ticket))

    for job in line:
        if not job.sync and job.caller.state == "waiting" and job.deadline <= end:
            job.caller.state = "lost"
    for c in callers:
        if c.sync and c.fresh:
            out.asked[c.minute] += 1
            out.served[c.minute] += c.state == "served"
        out.webhook_lost += c.state == "lost"
        out.failed += c.sync and c.state in ("failed", "waiting")
    out.recovered_min = recovery_minute(out.served, out.asked, out.depth, pool.gpus)
    out.left = list(line)
    return out


def event(t: float, name: str, job: Job, gpu: str | None = None, wait_s: float = 0.0) -> dict:
    e = {
        "ts": round(t, 3),
        "event": name,
        "key": job.key,
        "attempt": job.attempt,
        "model": job.model,
        "reply": "sync" if job.sync else "webhook",
        "deadline": round(job.deadline, 3),
    }
    if gpu:
        e |= {"gpu": gpu, "gpu_s": round(job.gpu_s, 3), "wait_s": round(max(0.0, wait_s), 3)}
    return e
