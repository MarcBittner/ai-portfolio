"""One control set, four audits: what the same evidence is worth in each, and what follows when it falls short."""
import calendar
import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

from .model import Book, Control, Regime

CMMC_FULL, CMMC_PASS, CMMC_PLAN_DAYS = 110, 88, 180
MARGIN = 7
SEARCH_DAYS = 730
WORST = ["na", "ok", "collect", "unknown", "fix", "missed", "open"]


@dataclass
class Window:
    first: date
    last: date
    state: str
    """ok, collect, unknown, fix, missed or open"""
    ready: date | None = None
    """The day a fix that starts today is in place."""
    reading: tuple[date, float] | None = None


def add_months(day: date, months: int) -> date:
    years, month = divmod(day.month - 1 + months, 12)
    year, month = day.year + years, month + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def passes(control: Control, regime: str, value: float) -> bool:
    limit = control.tests[regime].limit
    return value >= limit if control.more_is_better else value <= limit


def slices(first: date, last: date, months: int) -> list[tuple[date, date]]:
    out, n = [], 0
    while (a := add_months(first, n * months)) <= last:
        out.append((a, min(last, add_months(first, (n + 1) * months) - timedelta(days=1))))
        n += 1
    return out


def ready_on(control: Control, regime: str, reading: tuple[date, float], as_of: date) -> date:
    """When a fix that starts today shows a passing figure."""
    if control.grows_daily and control.more_is_better:
        return max(as_of, reading[0] + timedelta(days=math.ceil(control.tests[regime].limit - reading[1])))
    return as_of + timedelta(days=control.fix_days)


def windows(book: Book, control: Control, regime: Regime, system: str, readings: list[tuple[date, float]]) -> list[Window]:
    """The stretches of time in which this audit needs one passing reading from this system."""
    test = control.tests[regime.id]
    spans = [(regime.date - timedelta(days=test.window), regime.date)] if regime.id != "soc2" else slices(regime.start, regime.date, test.window)
    latest = readings[-1] if readings else None
    out = []
    for first, last in spans:
        inside = [r for r in readings if first <= r[0] <= last]
        # A period audit samples each test, so one bad reading stays. A point audit looks at the newest.
        good = inside and (all if regime.id == "soc2" else any)(
            passes(control, regime.id, v) for _, v in (inside if regime.id == "soc2" else inside[-1:]))
        if last < book.as_of or (regime.id == "soc2" and inside and not good):
            out.append(Window(first, last, "ok" if good else "missed", reading=inside[-1] if inside else None))
        elif good:
            out.append(Window(first, last, "ok", reading=inside[-1]))
        elif latest is None:
            out.append(Window(first, last, "unknown"))
        elif passes(control, regime.id, latest[1]):
            out.append(Window(first, last, "collect", reading=latest))
        else:
            ready = ready_on(control, regime.id, latest, book.as_of)
            out.append(Window(first, last, "fix" if ready <= last else "open", ready, latest))
    return out


def plan_allowed(control: Control) -> bool:
    return control.points <= 1 or control.plan_exempt


def closes_too_late(regime: Regime, rows: list[dict]) -> bool:
    """A CMMC plan of action must be closed 180 days after the assessment."""
    end = regime.date + timedelta(days=CMMC_PLAN_DAYS)
    return any(w.state == "open" and w.ready > end for r in rows for w in r["windows"])


def consequence(control: Control, regime: str, state: str, too_late: bool = False) -> str:
    """What an audit does with a control that is short on the day."""
    if regime == "soc2":
        return "Stays in the report as an exception" if state == "missed" else "Will be an exception in the report"
    if regime == "iso":
        return "Nonconformity, with a corrective action"
    if regime == "fedramp":
        return "Open high risk, stops the authorization" if control.risk == "high" else "Goes on the POA&M"
    if plan_allowed(control) and too_late:
        return "The fix comes after the 180 days a plan allows, so it may not wait on one"
    if plan_allowed(control):
        return f"Costs {control.points} point{'' if control.points == 1 else 's'}, may wait on a plan for 180 days"
    return f"Costs {control.points} points and may not wait on a plan"


def cells(book: Book, only: str | None = None) -> dict[tuple[str, str], dict]:
    readings = defaultdict(list)
    for e in sorted(book.evidence, key=lambda e: e.date):
        readings[e.control, e.system].append((e.date, e.value))
    out = {}
    for control in book.controls:
        for regime in (r for r in book.regimes if only in (None, r.id)):
            scope = [s for s in book.systems if s.id in control.systems and regime.id in s.scope]
            if regime.id not in control.tests or not scope:
                out[control.id, regime.id] = {"state": "na", "systems": []}
                continue
            rows = []
            for s in scope:
                w = windows(book, control, regime, s.id, readings[control.id, s.id])
                worst = max(w, key=lambda x: WORST.index(x.state))
                rows.append({"system": s.id, "state": worst.state, "windows": w, "worst": worst})
            state = max((r["state"] for r in rows), key=WORST.index)
            short = state in ("open", "missed")
            out[control.id, regime.id] = {"state": state, "systems": rows, "consequence": consequence(control, regime.id, state, closes_too_late(regime, rows)) if short else None}
    return out


def spare(mine: list[tuple[Control, dict]]) -> dict | None:
    """The fewest days between a fix and the day it is needed, and the controls that have only those."""
    left = {}
    for c, cell in mine:
        if days := [(w.last - w.ready).days for r in cell["systems"] for w in r["windows"] if w.state == "fix"]:
            left[c.id] = min(days)
    least = min(left.values(), default=None)
    return None if least is None else {"days": least, "controls": [c for c, n in left.items() if n == least]}


def verdict(book: Book, regime: Regime, table: dict) -> dict:
    """May this audit go ahead on its date, if every fix that can make it starts today?"""
    mine = [(c, table[c.id, regime.id]) for c in book.controls]
    short = [c for c, cell in mine if cell["state"] in ("open", "missed")]
    fixes = [c.id for c, cell in mine if any(w.state == "fix" for r in cell["systems"] for w in r["windows"])]
    unseen = [c.id for c, cell in mine if any(w.state == "unknown" for r in cell["systems"] for w in r["windows"])]
    out = {"regime": regime.id, "short": [c.id for c in short], "fixes": fixes, "unseen": unseen, "blockers": [], "spare": spare(mine)}
    if regime.id == "cmmc":
        lost = book.points_lost_elsewhere + sum(c.points for c in short)
        score = CMMC_FULL - lost
        out |= {"score": score, "blockers": [c.id for c in short if not plan_allowed(c) or closes_too_late(regime, table[c.id, regime.id]["systems"])]}
        go = not out["blockers"] and score >= CMMC_PASS
    elif regime.id == "fedramp":
        out["blockers"] = [c.id for c in short if c.risk == "high"]
        go = not out["blockers"]
    else:
        go = True
    out["go"] = "no" if not go else "unseen" if unseen else "plan" if short else "fix" if fixes else "yes"
    return out


def short_of(book: Book, regime_id: str) -> dict:
    return verdict(book, next(r for r in book.regimes if r.id == regime_id), cells(book, regime_id))


def moved(book: Book, regime_id: str, day: date) -> Book:
    return book.model_copy(update={"regimes": [r.model_copy(update={"date": day}) if r.id == regime_id else r for r in book.regimes]})


def descoped(book: Book, regime_id: str, system_id: str) -> Book:
    return book.model_copy(update={"systems": [
        s.model_copy(update={"scope": [x for x in s.scope if x != regime_id]}) if s.id == system_id else s for s in book.systems]})


def pulls(book: Book, table: dict) -> dict:
    """The fewest dates on which each owner must export evidence, with a week in hand wherever a window has room for it."""
    out, separate, separate_hours = [], 0, 0.0
    for control in book.controls:
        for system in book.systems:
            wanted = []
            for regime in book.regimes:
                for row in table[control.id, regime.id]["systems"]:
                    if row["system"] != system.id:
                        continue
                    for w in row["windows"]:
                        if w.state in ("collect", "unknown", "fix"):
                            wanted.append((max(w.first, w.ready or book.as_of, book.as_of), w.last, regime.id))
            separate += len(wanted)
            separate_hours += len(wanted) * control.hours
            # Each window is cut by the week in hand. Taking the one that ends first, on its last day, covers all with the fewest dates.
            def due(x):
                return max(x[0], x[1] - timedelta(days=MARGIN))
            wanted.sort(key=due)
            while wanted:
                stop = due(wanted[0])
                group = [x for x in wanted if x[0] <= stop]
                wanted = [x for x in wanted if x[0] > stop]
                first, last = max(x[0] for x in group), min(x[1] for x in group)
                out.append({"control": control.id, "system": system.id, "owner": system.owner, "from": first, "to": last,
                            "day": working_day(first, last), "serves": sorted({x[2] for x in group}), "windows": len(group), "hours": control.hours})
    out.sort(key=lambda p: (p["day"], p["owner"], p["control"], p["system"]))
    return {"list": out, "shared": len(out), "separate": separate, "hours": sum(p["hours"] for p in out), "separate_hours": separate_hours}


def working_day(first: date, last: date) -> date:
    """A week before the last day where there is room, and not on a weekend unless the window is one."""
    day = max(first, last - timedelta(days=MARGIN))
    for step in range(3):
        for d in (day - timedelta(days=step), day + timedelta(days=step)):
            if first <= d <= last and d.weekday() < 5:
                return d
    return day


def options(book: Book, table: dict, now: dict, base: dict) -> list[dict]:
    """Ways to let a stopped audit go ahead, each with what it does to the evidence calendar."""
    regime = next(r for r in book.regimes if r.id == now["regime"])
    out = []

    def effect(other: Book) -> dict:
        t = cells(other)
        after = verdict(other, next(r for r in other.regimes if r.id == regime.id), t)
        return {"go": after["go"], "short": after["short"], "score": after.get("score"), "spare": after["spare"], "pulls": pulls(other, t)["shared"] - base["shared"]}

    for system in book.systems:
        if regime.id not in system.scope or regime.id in system.core:
            continue
        other = descoped(book, regime.id, system.id)
        left = [s for s in other.systems if regime.id in s.scope]
        if left and short_of(other, regime.id)["go"] != "no":
            out.append({"kind": "scope", "system": system.id, **effect(other)})
    for n in range(1, SEARCH_DAYS + 1):
        day = regime.date + timedelta(days=n)
        if day.weekday() == 0 and short_of(moved(book, regime.id, day), regime.id)["go"] != "no":
            out.append({"kind": "date", "day": day, "weeks": round(n / 7), **effect(moved(book, regime.id, day))})
            break
    faster = []
    for cid in now["blockers"]:
        control = next(c for c in book.controls if c.id == cid)
        if control.grows_daily:
            faster = []
            break
        faster.append({"control": cid, "days": (regime.date - book.as_of).days, "planned": control.fix_days})
    if faster and (days := (regime.date - book.as_of).days) > 0:
        other = book.model_copy(update={"controls": [
            c.model_copy(update={"fix_days": min(c.fix_days, days)}) if c.id in now["blockers"] else c for c in book.controls]})
        if short_of(other, regime.id)["go"] != "no":
            out.append({"kind": "faster", "fixes": faster, **effect(other)})
    return out


def split_answers(book: Book) -> list[dict]:
    """Controls whose newest reading passes one audit and fails another on the same system."""
    newest = {}
    for e in sorted(book.evidence, key=lambda e: e.date):
        newest[e.control, e.system] = e
    out = []
    for control in book.controls:
        for system in book.systems:
            e = newest.get((control.id, system.id))
            if e is None or system.id not in control.systems:
                continue
            asked = [r.id for r in book.regimes if r.id in system.scope and r.id in control.tests]
            good = [r for r in asked if passes(control, r, e.value)]
            bad = [r for r in asked if r not in good]
            if good and bad:
                out.append({"control": control.id, "system": system.id, "value": e.value, "date": e.date, "passes": good, "fails": bad})
    return out


def assess(book: Book) -> dict:
    table = cells(book)
    calendar_ = pulls(book, table)
    verdicts = [verdict(book, r, table) for r in book.regimes]
    for v in verdicts:
        v["options"] = options(book, table, v, calendar_) if v["go"] == "no" else []
    return {
        "as_of": book.as_of, "verdicts": verdicts, "split": split_answers(book), "calendar": calendar_,
        "cells": [{"control": c, "regime": r, **{**cell, "systems": [
            {"system": s["system"], "state": s["state"], "windows": [vars(w) for w in s["windows"]]} for s in cell["systems"]]}}
            for (c, r), cell in table.items()],
    }
