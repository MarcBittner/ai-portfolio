"""Rules: what counts as a gap, what one absence breaks, and the report."""
from datetime import timedelta

from .records import FINDINGS, PEOPLE, REVIEWS, SYSTEMS, TODAY, VENDORS

RENEWAL_WINDOW = 60
ORDER = {"now": 0, "soon": 1, "later": 2}


def _months_later(day, months):
    return day + timedelta(days=round(months * 30.44))


def _short(person):
    return PEOPLE[person].split(" ")[0]


def _able(system):
    _, _, primary, _, others, *_ = system
    return {primary, *others}


def _trainee(system, extra):
    primary, backup = system[2], system[3]
    if backup:
        return backup
    load = {p: sum(p in _able(s) for s in SYSTEMS) + extra.count(p) for p in PEOPLE if p != primary}
    return min(load, key=lambda p: (load[p], p))


def _gap(gid, area, level, title, why, fix, owner, days):
    return {"id": gid, "area": area, "level": level, "title": title, "why": why, "fix": fix,
            "owner": _short(owner), "due": str(TODAY + timedelta(days=days))}


def gaps():
    found, training = [], []
    names = {s[0]: s[1] for s in SYSTEMS}
    for system in SYSTEMS:
        sid, name, primary, backup, others, every, last, runbook = system
        if len(_able(system)) < 2:
            who = _trainee(system, training)
            training.append(who)
            why = (f"{_short(backup)} is named as backup but has not been trained." if backup
                   else "No backup owner is named.")
            found.append(_gap(f"{sid}:cover", "Coverage", "now", f"Only {_short(primary)} can run {name}", why,
                              f"Cross-train {_short(who)}", who, 30))
        if last is None or _months_later(last, every) < TODAY:
            why = ("It has never been tested." if last is None
                   else f"Last tested {last}; the schedule is every {every} months.")
            found.append(_gap(f"{sid}:test", "Recovery", "now" if last is None else "soon",
                              f"Recovery test overdue: {name}", why, "Schedule a restore test", primary, 45))
        if not runbook:
            found.append(_gap(f"{sid}:runbook", "Documentation", "later", f"No runbook for {name}",
                              "A stand-in would have no written steps to follow.", "Write the runbook", primary, 60))
    for vid, vendor, sid, phi, baa, renews in VENDORS:
        if phi and not baa:
            found.append(_gap(f"{vid}:baa", "Vendors", "now", f"No signed BAA: {vendor}",
                              f"Handles health data for {names[sid]} without a business associate agreement.",
                              "Send the BAA for signature", "ana", 14))
        if (renews - TODAY).days <= RENEWAL_WINDOW:
            found.append(_gap(f"{vid}:renewal", "Vendors", "soon", f"Contract renews {renews}: {vendor}",
                              f"{(renews - TODAY).days} days left to review price, service and security terms.",
                              "Start the renewal review", "ana", 14))
    for fid, what, sid, severity, due, fixer in FINDINGS:
        late = (TODAY - due).days
        level = "now" if late > 0 else "soon"
        when = f"{late} days past due" if late > 0 else f"due {due}"
        found.append(_gap(fid, "Pen test", level, f"{severity.capitalize()} finding, {when}",
                          f"{what} ({names[sid]}).", "Assign the fix and a re-test", fixer, 14))
    for rid, what, _sid, every, last in REVIEWS:
        if _months_later(last, every) < TODAY:
            found.append(_gap(rid, "Access", "now" if rid == "rev-priv" else "soon", f"Review overdue: {what}",
                              f"Last done {last}; the schedule is every {every} month{'s' if every > 1 else ''}.",
                              "Run the review", "ana", 10))
    return sorted(found, key=lambda g: (ORDER[g["level"]], g["area"], g["id"]))


def stranded(out):
    """Systems nobody present can run when the people in `out` are away."""
    return [s[1] for s in SYSTEMS if not _able(s) - set(out)]


def assess(planned=(), out=()):
    planned = set(planned)
    found = [{**g, "planned": g["id"] in planned} for g in gaps()]
    matrix = [{"system": s[1], "cells": {p: "owns" if p == s[2] else "can" if p in s[4] else
                                         "untrained" if p == s[3] else "" for p in PEOPLE}} for s in SYSTEMS]
    return {
        "asof": str(TODAY),
        "people": PEOPLE,
        "gaps": found,
        "open": sum(not g["planned"] for g in found),
        "urgent": sum(not g["planned"] and g["level"] == "now" for g in found),
        "planned": sum(g["planned"] for g in found),
        "stranded": stranded(out),
        "systems": len(SYSTEMS),
        "matrix": matrix,
    }


def report(planned=()):
    r = assess(planned)
    single = [s[1] for s in SYSTEMS if len(_able(s)) < 2]
    lines = [f"Technology risk summary, {r['asof']} (made-up data)", "",
             f"{len(single)} of {r['systems']} critical systems depend on one person.",
             f"{len(r['gaps'])} gaps: {r['planned']} have an owner and a date, {r['open']} do not, "
             f"{r['urgent']} of those are urgent.",
             "A planned gap is still a risk until the work is done and checked.", ""]
    todo = [g for g in r["gaps"] if g["planned"]]
    rest = [g for g in r["gaps"] if not g["planned"] and g["level"] == "now"]
    lines += ["Planned:"] + ([f"- {g['due']} {g['owner']}: {g['fix']} ({g['title']})"
                              for g in sorted(todo, key=lambda g: g["due"])] or ["- nothing yet"])
    lines += ["", "Urgent with no plan:"] + ([f"- {g['title']}. {g['why']}" for g in rest] or ["- none"])
    return "\n".join(lines) + "\n"
