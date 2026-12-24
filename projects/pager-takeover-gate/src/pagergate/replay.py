"""Runs the monitors of a service over the recorded quarter and compares their pages with what really happened."""
import re
from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np

from .data import Dataset, Incident
from .query import Query, QueryError, evaluate, gaps, matches, parse, violates
from .terraform import File, Monitor, handles, pager_handles

LIMIT = {1: 10, 2: 20, 3: 60}  # minutes from the start of an incident to a page
EARLY = 360  # an alert that opened up to six hours before, and is still open, is an early warning
SAME = 30  # pages this close together are one interruption
FALSE_PER_WEEK = 1
RESIDENT = re.compile(r"(?i)(resident|patient|member)(?!_(count|group|total))|\bmrn\b|\bssn\b|\bdob\b|_dob\b|"
                      r"birth|diagnos|first_name|last_name|full_name")
WATCH = {"aws_ecs_service": ("aws.ecs.", "ecs."), "aws_sqs_queue": ("aws.sqs.",), "aws_db_instance": ("aws.rds.",)}


@dataclass
class Alert:
    monitor: str
    group: str
    event: str  # "alert" or "no data"
    at: int  # the minute people know
    until: int
    pages: bool


def spans(on: np.ndarray, off: np.ndarray) -> list[tuple[int, int]]:
    """Opens where `on`, closes where `off`, and keeps its state where neither is known."""
    known = on | off
    last = np.maximum.accumulate(np.where(known, np.arange(len(on)), -1))
    state = np.where(last >= 0, on[last], False)
    edge = np.diff(np.concatenate([[0], state.astype(np.int8), [0]]))
    return list(zip(np.flatnonzero(edge == 1).tolist(), np.flatnonzero(edge == -1).tolist(), strict=True))


def check(m: Monitor) -> tuple[Query | None, str]:
    if m.problem:
        return None, m.problem
    try:
        q = parse(m.query)
    except QueryError as e:
        return None, str(e)
    if m.critical is None:
        return None, "monitor_thresholds has no critical value"
    if m.critical != q.threshold:
        return None, f"the query compares with {q.threshold:g} but critical is {m.critical:g}"
    if m.recovery is not None and violates(np.array([m.recovery]), q.op, q.threshold)[0]:
        return None, "critical_recovery lies on the alert side of critical"
    return q, ""


def alerts(m: Monitor, q: Query, data: Dataset) -> list[Alert]:
    shift = 1 + -(-m.delay // 60)  # a minute is known once it is over
    out = []
    pages = bool(pager_handles(m.message, "alert"))
    for key, value in evaluate(q, data, m.full_window).items():
        on = violates(value, q.op, q.threshold)
        still = on if m.recovery is None else violates(value, q.op, m.recovery)
        off = ~np.isnan(value) & ~still
        out += [Alert(m.key, ", ".join(key), "alert", a + shift, b + shift, pages) for a, b in spans(on, off)]
    if m.no_data:
        pages = bool(pager_handles(m.message, "no data"))
        for key, gone in gaps(q, data).items():
            start = np.flatnonzero(~gone)
            if not len(start):
                continue
            gone = gone.copy()
            gone[:start[0]] = False  # a series that has not begun yet has not stopped
            for a, b in spans(gone, ~gone):
                if b - a >= m.no_data_minutes:
                    out.append(Alert(m.key, ", ".join(key), "no data", a + m.no_data_minutes + shift - 1, b + shift,
                                     pages))
    return out


def next_working(t: datetime) -> datetime:
    if t.hour >= 18:
        t = (t + timedelta(days=1)).replace(hour=0, minute=0)
    while t.weekday() >= 5:
        t = (t + timedelta(days=1)).replace(hour=0, minute=0)
    return t.replace(hour=8, minute=0) if t.hour < 8 else t


def night_of(t: datetime) -> str | None:
    return (t - timedelta(hours=12)).date().isoformat() if t.hour >= 22 or t.hour < 6 else None


def _read_at(minute: int, tier: int, data: Dataset) -> int:
    """Tier 3 rings in working hours only, so a page at night is read the next working morning."""
    if tier < 3:
        return minute
    return int((next_working(data.clock(minute)) - data.start).total_seconds() // 60)


def _covers(a: Alert, inc: Incident) -> bool:
    if a.at >= inc.start:
        return a.at <= inc.end + 15
    return a.at >= inc.start - EARLY and a.until > inc.start


def _number(v: float) -> str:
    return f"{v:,.0f}" if abs(v) >= 100 else f"{v:.3g}"


def _why(m: Monitor, q: Query, found: list[Alert], inc: Incident, tier: int, data: Dataset) -> dict:
    """What one monitor did during one incident, in words."""
    row = {"key": m.key, "name": m.name, "minutes": None, "pages": False}
    hits = [a for a in found if _covers(a, inc) and a.at < inc.end]
    paged = [a for a in hits if a.pages]
    if hits:
        a = min(paged or hits, key=lambda x: x.at)
        minutes = max(0, _read_at(a.at, tier, data) - _read_at(inc.start, tier, data))
        what = "saw no data" if a.event == "no data" else "fired"
        # This sentence can reach a model and the handover note.
        group = " for one resident" if any(RESIDENT.search(k) for k in q.by) else f" for {a.group}" if a.group else ""
        row["minutes"] = minutes
        when = "before the start" if a.at < inc.start else f"after {minutes} min"
        if a.pages:
            slow = f", {m.delay // 60} min of it evaluation_delay" if m.delay >= 60 and minutes > LIMIT[tier] else ""
            return row | {"pages": True, "why": f"{what}{group} {when}{slow}"}
        to = ", ".join(handles(m.message, a.event)) or "nobody"
        return row | {"why": f"{what}{group} {when}, but wrote only to {to}, which wakes nobody"}
    old = [a for a in found if a.at < inc.start and a.until > inc.start]
    if old:
        return row | {"why": f"was already alerting since {data.clock(old[0].at):%d %b %H:%M}, so nothing new rang"}
    values = evaluate(q, data, m.full_window)
    lo, hi = inc.start, min(inc.end, data.minutes)
    gone = [g for g in gaps(q, data).values() if g[lo:hi].mean() > 0.5]
    if gone:
        off = "no-data paging is off" if not m.no_data else f"no-data waits {m.no_data_minutes} min"
        return row | {"why": f"its metric stopped arriving, and {off}"}
    inside = np.concatenate([v[lo:hi] for v in values.values()])
    if np.isnan(inside).all():
        return row | {"why": "had no full window of data to compare"}
    high = q.op.startswith(">")
    peak = np.nanmax(inside) if high else np.nanmin(inside)
    split = " It looks at all groups together." if not q.by and _has_groups(q, data) else ""
    return row | {"why": f"{'peaked at' if high else 'fell only to'} {_number(peak)}, "
                         f"and needs {q.op} {_number(q.threshold)}.{split}"}


def _has_groups(q: Query, data: Dataset) -> bool:
    return any(sum(s.metric == t.metric and matches(s.tags, t.scope) for s in data.series) > 1 for t in q.terms)


def resident_tags(m: Monitor) -> list[str]:
    by = re.findall(r"by\s*\{([^{}]*)\}", m.query)
    names = [k.strip() for part in by for k in part.split(",")]
    names += re.findall(r"[{,]\s*!?([\w./-]+):", m.query)
    names += [v.strip() for v in re.findall(r"\{\{\s*([^#^/}][^}]*)\}\}", m.message)]
    names += [t for t in m.tags if not t.startswith(("service:", "team:"))]
    return list(dict.fromkeys(n for n in names if RESIDENT.search(n)))


def interruptions(paging: list[Alert]) -> list[list[Alert]]:
    groups = []
    for a in sorted(paging, key=lambda x: x.at):
        if groups and a.at - groups[-1][-1].at <= SAME:
            groups[-1].append(a)
        else:
            groups.append([a])
    return groups


def replay_service(name: str, tier: int, file: File, data: Dataset, run=alerts) -> dict:
    incidents = [i for i in data.incidents if i.service == name]
    monitors, found, blockers, readable = [], [], [], []
    for m in file.monitors:
        q, problem = check(m)
        mine = m.service == name
        entry = {"key": m.key, "name": m.name, "line": m.line, "query": m.query, "problem": problem, "mine": mine,
                 "handles": handles(m.message, "alert"), "pages": bool(pager_handles(m.message, "alert")), "alerts": 0}
        monitors.append(entry)
        if not mine:
            entry["problem"] = f"belongs to the service '{m.service}', not to {name}"
            continue
        if not problem:
            try:
                got = run(m, q, data)
            except QueryError as e:
                entry["problem"] = problem = str(e)
            else:
                entry["alerts"] = len(got)
                found += got
                readable.append((m, q, got))
        if problem:
            blockers.append(_blocker("cannot replay", f"{m.key}: {problem}. Unknown is not the same as quiet.", m))
        if tags := resident_tags(m):
            blockers.append(_blocker("resident data", f"{m.key} sends {', '.join(tags)} into the alert. "
                                     "Alert text leaves the platform and must not identify a resident. Take it out of the query and the message.", m))
        if entry["pages"] and not re.search(r"https?://\S", m.message):
            blockers.append(_blocker("no runbook", f"{m.key} rings a pager and links no runbook.", m))

    if not any(m["pages"] and m["mine"] for m in monitors):
        blockers.insert(0, _blocker("nobody paged", "No monitor of this service rings a pager."))

    results = []
    for inc in incidents:
        rows = [_why(m, q, got, inc, tier, data) for m, q, got in readable]
        times = [r["minutes"] for r in rows if r["pages"]]
        best = min(times, default=None)
        status = "missed" if best is None else "paged" if best <= LIMIT[tier] else "late"
        results.append({"id": inc.id, "summary": inc.summary, "start": inc.start, "end": inc.end,
                        "when": f"{data.clock(inc.start):%a %d %b, %H:%M}", "lasted": inc.end - inc.start,
                        "status": status, "minutes": best, "reported_by": inc.reported_by,
                        "phone_minutes": inc.reported - inc.start, "monitors": rows})
    bad = [r for r in results if r["status"] != "paged"]
    if bad:
        blockers.insert(0, _blocker("blind", f"{len(bad)} of {len(results)} incidents would not have paged anyone "
                                    f"within {LIMIT[tier]} minutes: {', '.join(r['id'] for r in bad)}."))

    groups = interruptions([a for a in found if a.pages])
    false = [g for g in groups if not any(_covers(a, i) for a in g for i in incidents)]
    weeks = max(1.0, data.days / 7)
    if len(false) / weeks > FALSE_PER_WEEK:
        blockers.append(_blocker("noise", f"{len(false)} pages with nothing wrong, {len(false) / weeks:.1f} a week. "
                                 f"The limit is {FALSE_PER_WEEK} a week."))
    nights = sorted({n for g in groups for a in g if tier < 3 and (n := night_of(data.clock(a.at)))})
    watched = [t.metric for m, q, _ in readable if pager_handles(m.message, "alert") for t in q.terms]
    notes = [f"{kind}.{res} is declared here, but no paging monitor reads its metrics." for kind, res in file.resources
             if kind in WATCH and not any(w.startswith(WATCH[kind]) for w in watched)]
    notes += [f"{m.key} reads an AWS metric without evaluation_delay. Those arrive minutes late, and the replay does "
              "not see that." for m, q, _ in readable
              if m.delay < 60 and any(t.metric.startswith("aws.") for t in q.terms)]
    if not incidents:
        notes.insert(0, "No incident of this service is on record, so no outage has tested its monitors.")
    return {"name": name, "tier": tier, "limit": LIMIT[tier], "ready": not blockers, "blockers": blockers,
            "incidents": results, "monitors": monitors, "alerts": len([a for a in found if a.pages]),
            "pages": len(groups), "false_pages": len(false), "nights": nights, "notes": notes,
            "marks": [{"at": g[0].at, "false": g in false} for g in groups[:400]],
            "chat": len(interruptions([a for a in found if not a.pages]))}


def _blocker(kind: str, text: str, m: Monitor | None = None) -> dict:
    return {"kind": kind, "text": text, "line": m.line if m else None}
