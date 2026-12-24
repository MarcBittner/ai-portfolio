"""Decide whether the old server can go on a day, and which day is the first that holds."""

import math
from dataclasses import dataclass, field, replace
from datetime import date, timedelta

from .finder import SOURCES, Finding, Read, find
from .names import Server
from .readers import DAY


@dataclass(frozen=True)
class Case:
    old: Server
    new: Server
    files: dict[str, str]
    start: date
    off: date
    later: dict[str, str] = field(default_factory=dict)
    later_on: date | None = None
    marks: dict[str, date] = field(default_factory=dict)
    hand_days: int = 3
    takes_address: bool = False


@dataclass(frozen=True)
class Item:
    finding: Finding
    state: str  # open, denied, waiting, clear or kept
    why: str
    changed: date | None
    ready: date
    change_by: date
    blocks: bool
    new_in_later: bool = False


@dataclass(frozen=True)
class Verdict:
    answer: str  # yes, no or unsure
    items: list[Item]
    earliest: date
    held_by: str | None
    gaps: list[str]
    warnings: list[str]
    errors: dict[str, str]
    aliases: dict[str, str]


def days(seconds: int) -> int:
    """Changes are done by 18:00 and the server goes off at 18:00, so any wait counts as whole days."""
    return math.ceil(seconds / DAY)


def judge(case: Case) -> Verdict:
    first = find(case.files, case.old, case.new)
    second = find(case.files | case.later, case.old, case.new) if case.later else None
    unread = {k: v for k, v in second.errors.items() if k in case.later} if second else {}
    if unread:
        # A later file that cannot be read proves nothing, so its earlier version still counts.
        second = find(case.files | {k: v for k, v in case.later.items() if k not in unread}, case.old, case.new)
        second.errors |= unread
    findings = dict(first.findings)
    if second:
        findings |= second.findings
    reread = {k for k in case.later if second and k not in second.errors}

    items: dict[str, Item] = {}
    for key, f in sorted(findings.items(), key=lambda kv: bool(kv[1].follows)):
        if f.follows and f.follows in items:
            items[key] = replace(items[f.follows], finding=f, blocks=False, why=f"Moves with {f.follows.split(':')[1]}.",
                                 new_in_later=False)
        else:
            gone = bool(second) and key not in second.findings
            items[key] = _item(case, f, gone, key not in first.findings, f.source in reread)
    last = second or first
    blocking = [i for i in items.values() if i.finding.level == "stops" and i.state != "kept" and not i.finding.follows]
    holder = max(blocking, key=lambda i: i.ready, default=None)
    earliest = max(holder.ready if holder else case.start, case.start)
    gaps = _gaps(case, last, bool(findings))
    answer = "no" if any(i.blocks for i in items.values()) else "unsure" if gaps else "yes"
    order = {"stops": 0, "weaker": 1, "cleanup": 2}
    ranked = sorted(items.values(), key=lambda i: (order[i.finding.level], not i.blocks, -i.ready.toordinal()))
    late = holder.finding.key if holder and holder.ready > case.start else None
    aliases = {a: f"{r.type} {r.value}" for a, r in first.names.aliases.items()}
    return Verdict(answer, ranked, earliest, late, gaps, last.warnings, first.errors | last.errors, aliases)


def _item(case: Case, f: Finding, gone: bool, is_new: bool, reread: bool) -> Item:
    wait = days(f.wait)
    mark = case.marks.get(f.key)
    seen = case.later_on or case.start
    change_by = case.off - timedelta(wait)

    def item(state: str, why: str, changed: date | None, ready: date) -> Item:
        blocks = f.level == "stops" and (state in ("open", "denied") or ready > case.off) and state != "kept"
        return Item(f, state, why, changed, ready, change_by, blocks, is_new)

    if case.takes_address and f.how == "address":
        return item("kept", f"The new server answers on {case.old.ip}, so this stays as it is.", None, case.start)
    if gone:
        # A clean file proves the setting changed, not that every device has picked it up.
        changed = min(mark, seen) if mark else seen
    # The role list still shows a role that has been moved away, until the server itself is taken apart.
    elif mark and reread and f.source != "roles" and mark <= seen:
        ready = seen + timedelta(wait + (case.hand_days if f.by_hand else 0))
        return item("denied", f"Marked as changed on {mark:%-d %b}, but the file from {seen:%-d %b} still says "
                              f"{f.value}.", None, ready)
    elif mark:
        changed = mark
    else:
        base = max(case.start, seen) if reread else case.start
        why = f"Not changed yet. Needs {f.wait_why}." if f.wait_why else "Not changed yet."
        return item("open", why.replace("Needs a device", "After that, a device").replace("Needs", "After that,"),
                    None, base + timedelta(wait + (case.hand_days if f.by_hand else 0)))
    ready = changed + timedelta(wait)
    if ready > case.off:
        return item("waiting", f"Changed on {changed:%-d %b}, but {f.wait_why}.", changed, ready)
    return item("clear", f"Changed on {changed:%-d %b}. Nothing uses the old server from {ready:%-d %b} on.",
                changed, ready)


def _gaps(case: Case, read: Read, any_found: bool) -> list[str]:
    out = []
    for source, shown in SOURCES.items():
        given = source in case.files or source in case.later
        if source in read.errors:
            out.append(f"{shown}: could not be read.")
        elif not given and not (source == "nps" and read.installed is not None and "NPAS" not in read.installed):
            out.append(f"{shown}: not given.")
    if not any_found and not out:
        out.append(f"No file mentions {case.old.name} or {case.old.ip}. Check the name and the address.")
    return out
