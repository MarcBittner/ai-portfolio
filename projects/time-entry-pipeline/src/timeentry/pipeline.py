"""Four stages: attribute each event to a matter, group runs into sessions, round to
six-minute increments, draft a description. Stages 1-3 are deterministic code."""

from __future__ import annotations

import math
import re
import time
from dataclasses import dataclass, field

from .data import MATTERS, NON_BILLABLE, Event, hhmm

STRONG_W, WEAK_W = 3.0, 1.0
MIN_SCORE, MIN_MARGIN = 3.0, 2.0
CONTEXT_GAP = 10
SESSION_GAP = 15
INCREMENT = 6


@dataclass
class Attribution:
    matter: str | None
    basis: str
    score: float
    runner_up: str | None = None
    candidates: list[str] = field(default_factory=list)


def _text(e: Event) -> str:
    return f"{e.title} {e.detail}".lower()


def score_matters(e: Event) -> dict[str, float]:
    t = _text(e)
    out = {}
    for mid, m in MATTERS.items():
        s = sum(STRONG_W for k in m["strong"] if k in t) + sum(WEAK_W for k in m["weak"] if k in t)
        if mid.split("-")[-1] in t:
            s += STRONG_W
        out[mid] = s
    return out


def attribute_event(e: Event) -> Attribution:
    t = _text(e)
    scores = score_matters(e)
    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    (m1, s1), (m2, s2) = ranked[0], ranked[1]
    if s1 == 0 and any(k in t for k in NON_BILLABLE):
        return Attribution("NB", "non-billable keyword", 0.0)
    if s1 >= MIN_SCORE and s1 - s2 >= MIN_MARGIN:
        return Attribution(m1, "keywords", s1, m2 if s2 else None)
    cands = [m for m, s in ranked if s > 0][:3]
    return Attribution(None, "ambiguous" if cands else "no signal", s1, m2 if s2 else None, cands)


def attribute(events: list[Event]) -> list[Attribution]:
    first = [attribute_event(e) for e in events]
    out = list(first)
    for i, e in enumerate(events):
        a = first[i]
        if a.matter is not None:
            continue
        near = [
            first[j].matter for j in (i - 1, i + 1)
            if 0 <= j < len(events) and first[j].matter not in (None, "NB")
            and abs(events[j].start - e.start) <= CONTEXT_GAP + (events[min(j, i)].dur)
        ]
        allowed = set(a.candidates) or set(MATTERS)
        agreeing = {m for m in near if m in allowed}
        if a.candidates and len(agreeing) == 1 and len(set(near)) == 1:
            out[i] = Attribution(agreeing.pop(), "neighbours", a.score, None, a.candidates)
    return out


@dataclass
class Entry:
    id: str
    matter: str
    start: int
    end: int
    event_ids: list[str]
    active_min: int
    billed_min: int
    flagged: bool
    basis: list[str]


def round_up(minutes: int) -> int:
    return max(INCREMENT, math.ceil(minutes / INCREMENT) * INCREMENT)


def group(events: list[Event], matters: list[str | None], bases: list[str] | None = None) -> list[Entry]:
    entries: list[Entry] = []
    cur: list[int] = []

    def close() -> None:
        if not cur:
            return
        evs = [events[i] for i in cur]
        active = sum(e.dur for e in evs)
        bs = sorted({(bases or [""] * len(events))[i] for i in cur} - {""})
        entries.append(Entry(
            f"t{len(entries)+1}", matters[cur[0]] or "", evs[0].start,
            evs[-1].start + evs[-1].dur, [e.id for e in evs], active, round_up(active),
            "neighbours" in bs, bs,
        ))

    for i, e in enumerate(events):
        m = matters[i]
        if m in (None, "NB"):
            close()
            cur = []
            continue
        if cur:
            prev = events[cur[-1]]
            if matters[cur[-1]] != m or e.start - (prev.start + prev.dur) > SESSION_GAP:
                close()
                cur = []
        cur.append(i)
    close()
    return entries


def run(events: list[Event], overrides: dict[str, str] | None = None) -> dict:
    t0 = time.perf_counter()
    atts = attribute(events)
    for i, e in enumerate(events):
        if overrides and overrides.get(e.id) in MATTERS:
            atts[i] = Attribution(overrides[e.id], "reviewer", 0.0)
    t1 = time.perf_counter()
    entries = group(events, [a.matter for a in atts], [a.basis for a in atts])
    t2 = time.perf_counter()
    review = [
        {"event_id": e.id, "candidates": a.candidates, "reason": a.basis}
        for e, a in zip(events, atts, strict=True) if a.matter is None
    ]
    return {
        "attributions": [vars(a) | {"event_id": e.id} for e, a in zip(events, atts, strict=True)],
        "entries": [vars(x) | {"label": MATTERS[x.matter]["name"], "from": hhmm(x.start),
                               "to": hhmm(x.end)} for x in entries],
        "review": review,
        "billed_hours": round(sum(x.billed_min for x in entries) / 60, 1),
        "active_min": sum(x.active_min for x in entries),
        "timing_ms": {"attribute": round((t1 - t0) * 1000, 2), "group_round": round((t2 - t1) * 1000, 2)},
    }


def tokens(s: str) -> set[str]:
    return set(re.findall(r"[a-z0-9][a-z0-9\-]*", s.lower()))
