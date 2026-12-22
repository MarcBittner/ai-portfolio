"""Release plan, money and options for one invented client implementation. Weekly granularity, no randomness."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, replace
from datetime import date, timedelta

START = date(2027, 1, 4)
HORIZON = 80
ROLES = {
    "design": {"name": "Product design", "hours": 60, "cost": 95, "bill": 170},
    "platform": {"name": "Platform engineering", "hours": 140, "cost": 105, "bill": 190},
    "integration": {"name": "Integration engineering", "hours": 80, "cost": 115, "bill": 205},
    "qa": {"name": "QA", "hours": 70, "cost": 80, "bill": 145},
}
CONTRACT = 620_000
SPENT = 96_000
LEAD_COST_PER_WEEK = 6_500
CONTRACTOR_HOURS = 40
CONTRACTOR_COST = 150
CONTRACTOR_RAMP = 2


@dataclass(frozen=True)
class Item:
    id: str
    release: str
    name: str
    role: str
    hours: int
    priority: str = "Must"
    not_before: int = 0
    after: tuple[str, ...] = ()


@dataclass(frozen=True)
class Release:
    id: str
    name: str
    committed: int
    test_weeks: int = 2


RELEASES = (
    Release("R1", "Agent console pilot", 10),
    Release("R2", "Billing and CRM integration", 18),
    Release("R3", "Self-service rollout", 21),
)

BACKLOG = (
    Item("D-1", "R1", "Agent console screens", "design", 150),
    Item("P-1", "R1", "Tailor the console to client workflows", "platform", 380, after=("D-1",)),
    Item("P-2", "R1", "Single sign-on and roles", "platform", 120),
    Item("I-1", "R1", "Read customer record from CRM API", "integration", 180),
    Item("Q-1", "R1", "Pilot test pack and accessibility pass", "qa", 140, after=("P-1",)),
    Item("P-3", "R1", "Saved views for team leads", "platform", 90, "Could"),
    Item("I-2", "R2", "Billing API adapter", "integration", 260, not_before=5),
    Item("I-3", "R2", "Order and case data flow to CRM", "integration", 160, after=("I-2",)),
    Item("P-4", "R2", "Adjustments and credits in console", "platform", 260, after=("I-2",)),
    Item("I-5", "R2", "Write case notes back to CRM", "integration", 160, "Should", after=("I-3",)),
    Item("P-5", "R2", "Bulk account actions", "platform", 110, "Should"),
    Item("D-2", "R2", "Billing screens", "design", 90),
    Item("Q-2", "R2", "End to end billing regression", "qa", 170, after=("I-3", "P-4", "I-5")),
    Item("D-3", "R3", "Self-service journeys", "design", 140),
    Item("P-6", "R3", "Customer portal flows", "platform", 420, after=("D-3",)),
    Item("I-4", "R3", "Provisioning system connector", "integration", 200),
    Item("Q-3", "R3", "Load and launch testing", "qa", 160, after=("P-6", "I-4")),
)

SCOPE_ADD = (
    Item("D-9", "R1", "Supervisor dashboard design", "design", 60, "Should"),
    Item("P-9", "R1", "Supervisor live dashboard", "platform", 220, "Should", after=("D-9",)),
)

CHANGES = {
    "sandbox": "Client billing API sandbox arrives 4 weeks late",
    "scope": "Client asks for a supervisor dashboard in the pilot",
    "leave": "Integration capacity halved in weeks 3 to 10",
    "freeze": "Shared test environment frozen in weeks 9 to 12",
}

OPTIONS = {
    "move": "Keep the scope, move the dates",
    "add": "Add a contractor",
    "narrow": "Narrow the releases that slip",
}


def week_date(week: int) -> str:
    return (START + timedelta(weeks=week)).strftime("%d %b %Y")


def items_for(changes: set[str]) -> list[Item]:
    items = list(BACKLOG)
    if "sandbox" in changes:
        items = [replace(i, not_before=i.not_before + 4) if i.id == "I-2" else i for i in items]
    if "scope" in changes:
        items += list(SCOPE_ADD)
    return items


def capacity(role: str, week: int, changes: set[str], extra: str | None) -> float:
    hours = ROLES[role]["hours"]
    if role == "integration" and "leave" in changes and 3 <= week <= 10:
        hours /= 2
    if role == extra and week >= CONTRACTOR_RAMP:
        hours += CONTRACTOR_HOURS
    return hours


def schedule(items: list[Item], changes: set[str], extra: str | None = None) -> dict:
    order = {r.id: n for n, r in enumerate(RELEASES)}
    queue = sorted(items, key=lambda i: (order[i.release], i.priority != "Must"))
    left = {i.id: float(i.hours) for i in queue}
    finish: dict[str, int] = {}
    started: dict[str, int] = {}
    for week in range(HORIZON):
        if len(finish) == len(queue):
            break
        free = {role: capacity(role, week, changes, extra) for role in ROLES}
        ready = {i.id for i in queue if week >= i.not_before and all(finish.get(a, HORIZON) <= week for a in i.after)}
        for item in queue:
            if item.id in finish or item.id not in ready:
                continue
            # one item cannot absorb more than a full role in a week
            take = min(free[item.role], left[item.id])
            free[item.role] -= take
            if take > 0:
                started.setdefault(item.release, week)
            left[item.id] -= take
            if left[item.id] <= 0:
                finish[item.id] = week + 1
    if len(finish) != len(queue):
        raise ValueError("plan does not finish inside the horizon")
    env_free = 0
    rows = []
    for rel in RELEASES:
        build = max(finish[i.id] for i in queue if i.release == rel.id)
        week, tested, test_start = max(build, env_free), 0, None
        while tested < rel.test_weeks:
            if not ("freeze" in changes and 9 <= week <= 12):
                test_start = week if test_start is None else test_start
                tested += 1
            week += 1
        env_free = week
        rows.append({
            "id": rel.id, "name": rel.name, "build_start": started[rel.id], "build_done": build, "test_start": test_start, "release_week": week,
            "committed_week": rel.committed, "weeks_late": max(0, week - rel.committed),
            "date": week_date(week), "committed_date": week_date(rel.committed),
        })
    return {"releases": rows, "finish": finish}


def money(items: list[Item], plan: dict, changes: set[str], extra: str | None) -> dict:
    end = plan["releases"][-1]["release_week"]
    work = sum(i.hours * ROLES[i.role]["cost"] for i in items)
    premium = 0
    if extra:
        last = max(plan["finish"][i.id] for i in items if i.role == extra)
        hired_weeks = max(0, last - CONTRACTOR_RAMP)
        premium = hired_weeks * CONTRACTOR_HOURS * (CONTRACTOR_COST - ROLES[extra]["cost"])
    etc = work + premium + end * LEAD_COST_PER_WEEK
    change_order = sum(i.hours * ROLES[i.role]["bill"] for i in SCOPE_ADD) if "scope" in changes else 0
    revenue = CONTRACT + change_order
    eac = SPENT + etc
    return {
        "spent": SPENT, "etc": etc, "eac": eac, "contract": CONTRACT, "change_order": change_order,
        "revenue": revenue, "profit": revenue - eac, "margin_pct": round(100 * (revenue - eac) / revenue, 1),
    }


def result(items: list[Item], changes: set[str], extra: str | None = None) -> dict:
    plan = schedule(items, changes, extra)
    return {
        "releases": plan["releases"],
        "money": money(items, plan, changes, extra),
        "weeks_late": sum(r["weeks_late"] for r in plan["releases"]),
        "end_week": plan["releases"][-1]["release_week"],
    }


def narrowed(items: list[Item], changes: set[str]) -> tuple[list[Item], list[Item]]:
    late = {r["id"] for r in schedule(items, changes)["releases"] if r["weeks_late"]}
    moved = [i for i in items if i.release in late and i.release != RELEASES[-1].id and i.priority != "Must"]
    ids = {i.id for i in moved}
    kept = [replace(i, release=RELEASES[-1].id) if i.id in ids
            else replace(i, after=tuple(a for a in i.after if a not in ids)) for i in items]
    return kept, moved


def option(key: str, items: list[Item], changes: set[str]) -> dict:
    out = {"key": key, "title": OPTIONS[key], "available": True}
    if key == "move":
        out |= result(items, changes)
        out["users"] = "Every feature ships. Users wait for the later dates."
    elif key == "add":
        tries = {role: result(items, changes, role) for role in ROLES}
        role = min(tries, key=lambda r: (tries[r]["weeks_late"], -tries[r]["money"]["profit"]))
        out |= tries[role]
        out["role"] = role
        out["title"] = f"Add a contractor in {ROLES[role]['name']}"
        out["users"] = (f"Every feature ships. The contractor adds {CONTRACTOR_HOURS} hours a week "
                        f"after {CONTRACTOR_RAMP} weeks to learn the system.")
    else:
        smaller, moved = narrowed(items, changes)
        out |= result(smaller, changes)
        out["moved"] = [{"id": i.id, "name": i.name, "from": i.release} for i in moved]
        out["available"] = bool(moved)
        out["users"] = ("Not on day one, moved to " + RELEASES[-1].id + ": " + ", ".join(i.name for i in moved) + "."
                        if moved else "No lower priority work sits in a release that slips, so nothing can move.")
    return out


def recommend(options: list[dict]) -> dict:
    usable = [o for o in options if o["available"]]
    best = min(usable, key=lambda o: (o["weeks_late"], -o["money"]["profit"]))
    if best["weeks_late"] == 0:
        why = "It keeps every committed date" + (
            " and leaves the most margin of the options that do."
            if sum(o["weeks_late"] == 0 for o in usable) > 1 else ".")
    else:
        why = f"No option keeps every date. It has the fewest release weeks late ({best['weeks_late']})."
    return {"key": best["key"], "why": why}


def analyse(changes: list[str]) -> dict:
    chosen = {c for c in changes if c in CHANGES}
    items = items_for(chosen)
    options = [option(k, items, chosen) for k in OPTIONS]
    return {
        "changes": [CHANGES[c] for c in CHANGES if c in chosen],
        "baseline": result(list(BACKLOG), set()),
        "current": options[0],
        "options": options,
        "recommended": recommend(options),
    }


def backlog_csv(changes: list[str], key: str) -> str:
    chosen = {c for c in changes if c in CHANGES}
    items = items_for(chosen)
    if key == "narrow":
        items, _ = narrowed(items, chosen)
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Issue key", "Summary", "Issue Type", "Fix Version", "Component", "Priority",
                "Original Estimate (h)", "Blocked by"])
    names = {r.id: f"{r.id} {r.name}" for r in RELEASES}
    for i in sorted(items, key=lambda i: (i.release, i.id)):
        w.writerow([i.id, i.name, "Story", names[i.release], ROLES[i.role]["name"],
                    {"Must": "Highest", "Should": "Medium", "Could": "Low"}[i.priority], i.hours, " ".join(i.after)])
    return out.getvalue()
