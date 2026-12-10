"""Deterministic simulation of one urgent alert going out through shared queues.

One tick is 10 seconds. A dispatcher moves jobs from the inbound queue to one queue per
channel; each channel drains at its provider's rate. A full channel queue pushes back on
the dispatcher instead of growing without limit."""

from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass, field
from functools import lru_cache

TICK_S = 10
HORIZON = 180
DEADLINE = 30
FAMILIES = 3000
SLO = 0.99
ALERTS_PER_MONTH = 12
DISPATCH = 250
QUEUE_LIMIT = 4000
RATES = {"app": 300, "text": 90, "email": 200, "voice": 25}
BACKUP_TEXT_RATE = 90
CHANNELS = tuple(RATES)

CHANGES = {
    "priority_lane": "Give urgent alerts their own lane ahead of newsletters",
    "more_workers": "Double the dispatch workers",
    "backup_carrier": "Send texts through a second carrier as well",
    "channel_fallback": "When a channel fails, try the family's next allowed channel",
}


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    story: str
    message: str
    backlog: int
    text_rate: int = RATES["text"]
    app_down: bool = False
    expected: frozenset[str] = frozenset()


SCENARIOS = {s.id: s for s in (
    Scenario(
        "newsletter", "Early dismissal while the newsletter is sending",
        "A storm closes school at noon. The district newsletter, 16,000 messages, "
        "entered the queue two minutes earlier.",
        "Maple Valley schools close at 12:00 today because of the storm. "
        "Buses leave at 12:15.",
        16000, expected=frozenset({"priority_lane"})),
    Scenario(
        "carrier", "The text carrier slows to a crawl",
        "A shelter-in-place notice goes out while the main text carrier is accepting "
        "only a sixth of its normal rate.",
        "All Cedar Hill campuses are sheltering in place. Students are safe. "
        "Please do not drive to school.",
        400, text_rate=15, expected=frozenset({"backup_carrier"})),
    Scenario(
        "app_outage", "App notifications stop arriving",
        "The app notification provider rejects every send. Half of families "
        "prefer the app.",
        "Bus route 7 is delayed 40 minutes. Riders are waiting inside the library.",
        400, app_down=True, expected=frozenset({"channel_fallback"})),
    Scenario(
        "bad_morning", "Newsletter backlog and a slow carrier at once",
        "Two problems on the same morning: the newsletter is still sending and the "
        "text carrier is slow.",
        "A water main break closes Lincoln Elementary today. Pick up at the "
        "middle school gym.",
        16000, text_rate=15, expected=frozenset({"priority_lane", "backup_carrier"})),
    Scenario(
        "quiet", "An ordinary day",
        "A routine two-hour delay notice with healthy providers. The right answer "
        "is to change nothing.",
        "School starts two hours late tomorrow because of fog.",
        400),
)}

FIRST = ("Rivera", "Nguyen", "Okafor", "Haddad", "Kim", "Silva", "Petrov", "Johnson",
         "Garcia", "Chen", "Mensah", "Larsen", "Patel", "Moreno", "Yusuf", "Brooks")
LANGS = (("English", 62), ("Spanish", 22), ("Vietnamese", 6), ("Arabic", 4),
         ("Mandarin", 4), ("Somali", 2))
SCHOOLS = ("Lincoln Elementary", "Cedar Hill Middle", "Maple Valley High", "Birch Primary")


@dataclass(frozen=True)
class Family:
    id: str
    name: str
    school: str
    language: str
    allowed: tuple[str, ...]  # preferred channel first; a channel not listed has no consent
    dead: frozenset[str]  # contacts on file that no longer work

    @property
    def reachable(self) -> bool:
        return any(c not in self.dead for c in self.allowed)


@lru_cache(maxsize=16)
def families(seed: int) -> tuple[Family, ...]:
    r = random.Random(seed)
    out = []
    for i in range(FAMILIES):
        pref = r.choices(CHANNELS, weights=(50, 30, 12, 8))[0]
        others = [c for c, p in (("text", .82), ("email", .93), ("voice", .35),
                                 ("app", .25)) if c != pref and r.random() < p]
        others.sort(key=("text", "email", "voice", "app").index)
        allowed = (pref, *others)
        dead = set()
        if r.random() < 0.004:
            dead.add(pref)
        if r.random() < 0.002:
            dead.update(allowed)
        out.append(Family(
            f"F{i + 1:04d}", f"{r.choice(FIRST)} family", r.choice(SCHOOLS),
            r.choices([n for n, _ in LANGS], weights=[w for _, w in LANGS])[0],
            allowed, frozenset(dead)))
    return tuple(out)


@dataclass
class Job:
    family: int  # -1 for bulk
    channel: str
    tries: int = 0
    used: tuple[str, ...] = ()


@dataclass
class Result:
    scenario: str
    plan: frozenset[str]
    delivered_at: list[int | None]
    log: list[list[tuple[int, str, str]]]
    depth: list[tuple[int, int]] = field(default_factory=list)
    backup_texts: int = 0
    bulk_done_at: int | None = None
    consent_breaks: int = 0


@lru_cache(maxsize=24)  # a Result holds every family's log; the host has 256 MB
def run(scenario_id: str, plan: frozenset[str] = frozenset(), seed: int = 1) -> Result:
    sc = SCENARIOS[scenario_id]
    fams = families(seed)
    r = random.Random(seed * 7919)
    res = Result(scenario_id, plan, [None] * len(fams), [[] for _ in fams])
    priority = "priority_lane" in plan

    # Without a priority lane everything is first in, first out, so the backlog goes first.
    urgent: deque[Job] = deque()
    inbound: deque[Job] = deque(
        Job(-1, "email" if r.random() < .8 else "app") for _ in range(sc.backlog))
    for i, f in enumerate(fams):
        (urgent if priority else inbound).append(Job(i, f.allowed[0]))
    lanes = {c: (deque(), deque()) for c in CHANNELS}
    bulk_left = sc.backlog
    retries: dict[int, list[Job]] = {}

    def put(job: Job) -> None:
        high, normal = lanes[job.channel]
        (high if priority and job.family >= 0 else normal).append(job)

    for t in range(1, HORIZON + 1):
        for job in retries.pop(t, []):
            put(job)
        budget = DISPATCH * (2 if "more_workers" in plan else 1)
        for source in (urgent, inbound):
            while budget and source:
                high, normal = lanes[source[0].channel]
                if len(normal if source[0].family < 0 or not priority else high) >= QUEUE_LIMIT:
                    break
                put(source.popleft())
                budget -= 1
        for channel in CHANNELS:
            rate = RATES[channel]
            if channel == "text":
                rate = sc.text_rate
                if "backup_carrier" in plan:
                    rate += BACKUP_TEXT_RATE
            high, normal = lanes[channel]
            for slot in range(rate):
                if not (high or normal):
                    break
                job = high.popleft() if high else normal.popleft()
                if channel == "text" and slot >= sc.text_rate:
                    res.backup_texts += 1
                if job.family < 0:
                    bulk_left -= 1
                    if not bulk_left:
                        res.bulk_done_at = t
                    continue
                f = fams[job.family]
                if channel not in f.allowed:
                    res.consent_breaks += 1
                dead = channel in f.dead
                down = channel == "app" and sc.app_down
                flaky = r.random() < 0.02
                if not (dead or down or flaky):
                    if res.delivered_at[job.family] is None:
                        res.delivered_at[job.family] = t
                    res.log[job.family].append((t, channel, "delivered"))
                    continue
                why = ("contact no longer works" if dead else
                       "provider rejected the send" if down else "temporary error")
                res.log[job.family].append((t, channel, why))
                used = job.used + (channel,)
                nxt = next((c for c in f.allowed if c not in used), None)
                if "channel_fallback" in plan and (dead or down or job.tries) and nxt:
                    retries.setdefault(t + 1, []).append(Job(job.family, nxt, 0, used))
                elif job.tries < 2:
                    retries.setdefault(t + 3, []).append(
                        Job(job.family, channel, job.tries + 1, job.used))
        waiting_urgent = len(urgent) + sum(len(h) for h, _ in lanes.values())
        waiting_other = len(inbound) + sum(len(n) for _, n in lanes.values())
        res.depth.append((waiting_urgent, waiting_other))
    return res


def clock(tick: int) -> str:
    s = tick * TICK_S
    return f"{s // 60}:{s % 60:02d}"


def status_of(res: Result, i: int, fam: Family) -> str:
    if not fam.reachable:
        return "call"
    at = res.delivered_at[i]
    if at is None:
        return "missed"
    return "on_time" if at <= DEADLINE else "late"


def summary(res: Result, seed: int = 1) -> dict:
    fams = families(seed)
    counts = {"on_time": 0, "late": 0, "missed": 0, "call": 0}
    for i, f in enumerate(fams):
        counts[status_of(res, i, f)] += 1
    reachable = len(fams) - counts["call"]
    bad = counts["late"] + counts["missed"]
    budget = round(reachable * ALERTS_PER_MONTH * (1 - SLO))
    times = sorted(t for t in res.delivered_at if t is not None)
    p = None
    need = int(reachable * SLO + 0.999)
    if len(times) >= need:
        p = clock(times[need - 1])
    return {
        **counts,
        "reachable": reachable,
        "on_time_pct": round(100 * counts["on_time"] / reachable, 1),
        "meets_slo": counts["on_time"] / reachable >= SLO,
        "time_to_99": p,
        "budget_total": budget,
        "budget_used_pct": round(100 * bad / budget),
        "backup_texts": res.backup_texts,
        "newsletter_done": clock(res.bulk_done_at) if res.bulk_done_at else None,
        "consent_breaks": res.consent_breaks,
    }
