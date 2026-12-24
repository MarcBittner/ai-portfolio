"""From the page log, the roster and the reader's choices to what a manager decides on Monday."""

from collections import defaultdict
from dataclasses import asdict, replace
from datetime import date, timedelta

from . import replay, rota, terraform
from .model import BOUNDARIES, Change, Page, Person, Result

LABEL = {"commercial": "Commercial", "fedramp": "FedRAMP"}


def key_of(page: Page) -> str:
    return f"{page.boundary}/{page.alert}"


def describe(change: Change | None) -> str:
    if change is None or change.empty:
        return "leave as it is"
    if change.mute:
        return "mute"
    parts = []
    if change.hold:
        parts.append(f"page only after {change.hold} min")
    if change.group:
        parts.append(f"group repeats within {change.group} min")
    if change.ticket:
        parts.append("ticket, not page")
    return " + ".join(parts)


def count(n: int, thing: str) -> str:
    return f"{n} {thing}" + ("" if n == 1 else "s")


def problems(result: Result, change: Change) -> list[str]:
    out = []
    if result.lost:
        out.append(f"{count(len(result.lost), 'real page')} would never be sent")
    elif change.mute:
        out.append("a mute leaves no record: send a ticket instead")
    if result.late:
        out.append(f"{count(len(result.late), 'real page')} would arrive too late")
    if result.hidden:
        out.append(f"{count(len(result.hidden), 'real page')} would be hidden behind an earlier page")
    return out


def woken(delivered: list, people: dict[str, Person], weeks: float) -> float:
    """Nights on which somebody was woken, per week."""
    nights = {replay.night_of(when, people[p.paged]) for p, when in delivered
              if replay.is_night(when, people[p.paged])}
    return round(len(nights) / weeks, 1)


def analyse(pages: list[Page], team: list[Person], *, changes: dict[str, Change], signed: dict[str, Change],
            signer: str, limit: float, start: date, weeks: int, clear_name: str = "",
            clear_from: date | None = None) -> dict:
    people = {p.name: p for p in team}
    grouped: dict[str, list[Page]] = defaultdict(list)
    for page in pages:
        grouped[key_of(page)].append(page)
    first_day = min(p.fired_at for p in pages).date()
    last_day = max(p.fired_at for p in pages).date()
    n_days = (last_day - first_day).days + 1
    log_weeks = max(1, n_days / 7)  # a log shorter than a week is not scaled up
    span = count(n_days // 7, "week") if n_days % 7 == 0 else count(n_days, "day")

    rules, shipped, best, proposed_total = [], {}, {}, Result()
    for key, group in grouped.items():
        recommended, recommended_result = replay.recommend(group, people)
        chosen = changes.get(key, Change())
        result = replay.replay_rule(group, chosen, people)
        needs = replay.needs_signoff(group, chosen)
        is_signed = needs and bool(signer) and signed.get(key) == chosen
        issues = problems(result, chosen)
        waits = needs and not is_signed and not issues
        ships = not chosen.empty and not issues and not waits
        shipped[key] = result if ships else replay.replay_rule(group, Change(), people)
        best[key] = recommended_result
        for name in ("pages_before", "pages_after", "night_before", "night_after", "tickets"):
            setattr(proposed_total, name, getattr(proposed_total, name) + getattr(result, name))
        for name in ("lost", "late", "hidden"):
            getattr(proposed_total, name).extend(getattr(result, name))
        ordered = sorted(group, key=lambda p: (p.fired_at, p.id))
        rules.append({
            "key": key,
            "alert": group[0].alert,
            "boundary": group[0].boundary,
            "severity": min(p.severity for p in group),
            "security": any(p.kind == "security" for p in group),
            "pages": len(group),
            "real": sum(p.real for p in group),
            "night": result.night_before,
            "chosen": asdict(chosen),
            "chosen_text": describe(chosen),
            "recommended": asdict(recommended) if recommended else None,
            "recommended_text": describe(recommended) if recommended else "",
            "recommended_needs_signoff": bool(recommended) and replay.needs_signoff(group, recommended),
            "signed": is_signed,
            "waits_signoff": waits,
            "after": result.pages_after,
            "night_after": result.night_after,
            "tickets": result.tickets,
            "problems": issues,
            "ships": ships,
            "every_time_action": len(group) >= 4 and all(p.real for p in group),
            "log": [{"id": p.id, "fired_at": p.fired_at.strftime("%Y-%m-%d %H:%MZ"), "paged": p.paged,
                     "local": replay.local(p.fired_at, people[p.paged]).strftime("%a %H:%M"),
                     "open_min": p.open_min, "outcome": p.outcome, "incident": p.incident, "real": p.real,
                     "fate": result.fate[p.id], "bad": p.id in result.lost + result.late + result.hidden}
                    for p in ordered],
        })
    rules.sort(key=lambda r: (r["boundary"] != "fedramp", -r["night"], -r["pages"], r["alert"]))

    before = [(p, p.fired_at) for p in pages]
    after = [item for result in shipped.values() for item in result.delivered]
    load = {}
    for boundary in BOUNDARIES:
        here = [(p, w) for p, w in before if p.boundary == boundary]
        if here:
            load[boundary] = {
                "before": woken(here, people, log_weeks),
                "after": woken([(p, w) for p, w in after if p.boundary == boundary], people, log_weeks),
                "best": woken([(p, w) for r in best.values() for p, w in r.delivered if p.boundary == boundary],
                              people, log_weeks),
            }

    unsent = set(proposed_total.lost + proposed_total.hidden)
    still_paged = {p.incident for p in pages if p.id not in unsent}
    roster = team
    if clear_name in people and clear_from:
        person = people[clear_name]
        if not person.cleared or (person.cleared_from and person.cleared_from > clear_from):
            team = [replace(p, cleared=True, cleared_from=clear_from) if p.name == clear_name else p for p in team]
    plan = rota.build(team, start, weeks)

    return {
        "rules": rules,
        "noisiest": [r["key"] for r in sorted(rules, key=lambda r: (-r["pages"], r["key"]))[:5]],
        "settings_tried": replay.TRIED,
        "log_span": span,
        "totals": {
            "pages": len(pages),
            "proposed_pages": proposed_total.pages_after,
            "proposed_lost": len(proposed_total.lost),
            "proposed_late": len(proposed_total.late),
            "proposed_hidden": len(proposed_total.hidden),
            "proposed_incidents_lost": sorted({p.incident for p in pages if p.incident} - still_paged),
            "can_ship_pages": len(after),
            "tickets": sum(r.tickets for r in shipped.values()),
        },
        "load": load,
        "limit": limit,
        "grid": grid(pages, after, roster, people, first_day, last_day),
        "rota": plan,
        "cleared": {p.name: p.cleared for p in team},
        "decisions": decisions(rules, load, limit, plan, team, weeks, span),
        "terraform": terraform.render(rules, signer, span),
    }


def grid(pages, after, team, people, first_day: date, last_day: date) -> dict:
    """One row per engineer, one cell per night: was it quiet, still woken, or spared by the changes?"""
    was: dict = defaultdict(set)
    still: dict = defaultdict(set)
    for p, when in [(p, p.fired_at) for p in pages]:
        if replay.is_night(when, people[p.paged]):
            was[p.paged, replay.night_of(when, people[p.paged])].add(p.boundary)
    for p, when in after:
        if replay.is_night(when, people[p.paged]):
            still[p.paged, replay.night_of(when, people[p.paged])].add(p.boundary)
    nights = [night for _, night in was] + [first_day, last_day]
    start, end = min(nights), max(nights)
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    rows = []
    for person in team:
        cells = []
        for day in days:
            now, then = still.get((person.name, day)), was.get((person.name, day))
            bounds = now or then
            cells.append("" if not bounds else
                         ("woken" if now else "spared") + ":" + ("fedramp" if "fedramp" in bounds else "commercial"))
        rows.append({"name": person.name, "cleared": person.cleared, "cells": cells,
                     "woken": sum(c.startswith("woken") for c in cells),
                     "before": sum(bool(c) for c in cells)})
    return {"days": [d.isoformat() for d in days], "rows": rows}


def decisions(rules, load, limit, plan, team, weeks, span) -> list[dict]:
    """The Monday list, worst first. Each entry says why, so a changed input changes the advice visibly."""
    out = []
    empty = plan["unfilled"]
    if empty:
        dates = sorted({u["week"] for u in empty})
        fed = [u for u in empty if u["slot"].startswith("fedramp")]
        why = []
        for week in plan["weeks"]:
            if week["week"] in dates:
                why.append(f"Cleared and not on leave in the week of {week['week']}: "
                           f"{', '.join(week['cleared_available']) or 'nobody'}.")
        out.append({"level": "stop",
                    "title": f"Schedule has {count(len(empty), 'empty slot')}, week of {', '.join(dates)}",
                    "why": " ".join(why) if fed else "Not enough people who are not on leave.",
                    "do": "Get another engineer cleared before that week, or move the leave." if fed
                    else "Move leave or borrow cover."})
    for boundary, value in load.items():
        if value["after"] <= limit:
            continue
        after, best = f"{value['after']:g}", f"{value['best']:g}"
        if value["best"] <= limit:
            unsigned = any(r["boundary"] == boundary and r["recommended_needs_signoff"] and not r["signed"]
                           for r in rules)
            out.append({"level": "act", "title": f"{LABEL[boundary]} on-call is woken {after} nights a week",
                        "why": f"Limit {limit:g}. The safe alert changes bring it to {best}.",
                        "do": "Apply the safe alert changes" + (" and get the security sign-off." if unsigned else ".")})
            continue
        loud = sorted((r for r in rules if r["boundary"] == boundary and not r["recommended"] and r["night"]),
                      key=lambda r: -r["night"])[:2]
        names = ", ".join(f"{r['alert']} ({r['night']} night pages in {span})" for r in loud)
        out.append({"level": "stop",
                    "title": f"{LABEL[boundary]} on-call stays over the limit: {best} nights a week even with the safe changes",
                    "why": f"None of the {replay.TRIED} settings tried is both safe and quieter "
                           f"for {names}."
                    if names else f"Limit {limit:g}. What is left after the safe changes is mostly real work.",
                    "do": "Take planned work off the sprint and fix the cause"
                    + (f" of {loud[0]['alert']}." if loud else ".")})
    waiting = [r["alert"] for r in rules if r["waits_signoff"]]
    if waiting:
        out.append({"level": "act", "title": f"Security sign-off needed for {', '.join(waiting)}",
                    "why": "The replay is clean, but a security signal inside FedRAMP is not changed by operations alone.",
                    "do": "Ask your security partner."})
    ready = [r for r in rules if r["ships"]]
    if ready:
        before = sum(r["pages"] for r in ready)
        after = sum(r["after"] for r in ready)
        out.append({"level": "ok", "title": f"Ship {count(len(ready), 'alert change')}",
                    "why": f"On those alerts {before} pages become {after}, with no real page lost, late or hidden.",
                    "do": "Download the Terraform and send it for review."})
    cleared = [p.name for p in team if p.cleared]
    others = [p.name for p in team if not p.cleared]
    if cleared and others and not empty:
        def mean(names):
            return round(sum(plan["shifts"][n] for n in names) / len(names), 1)

        if mean(cleared) >= mean(others) + 1:
            out.append({"level": "act", "title": f"Cleared engineers are on call {mean(cleared)} of {weeks} weeks",
                        "why": f"Everyone else: {mean(others)}. Only cleared people may take FedRAMP slots.",
                        "do": "Start screening for one more engineer."})
    automate = [r["alert"] for r in rules if r["every_time_action"]]
    if automate:
        out.append({"level": "act", "title": f"Automate: {', '.join(automate[:3])}",
                    "why": "Every page needed someone to act, so do not quiet it. Script the fix instead.",
                    "do": "Give one engineer the runbook job this sprint."})
    if not out:
        out.append({"level": "ok", "title": "Nothing to decide this week",
                    "why": f"Every slot is covered and on-call is within {limit:g} woken nights a week.", "do": ""})
    return out
