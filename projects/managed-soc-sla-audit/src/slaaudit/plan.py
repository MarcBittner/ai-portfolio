"""One change per alert type for next month, chosen by the waiting it would have removed this month."""
import math
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from .clock import Ruling, duration
from .contract import Contract
from .errors import InputError
from .records import Case

WEEKS_A_MONTH = 52 / 12
MAX_TYPES = 60


class Settings(BaseModel):
    hours_per_week: float = Field(default=3, ge=0, le=80, allow_inf_nan=False)
    minutes_per_case: int = Field(default=45, ge=1, le=600)
    automation_percent: int = Field(default=0, ge=0, le=100)
    after_hours_cover: bool = False
    false_containments: int = Field(default=2, ge=0, le=1000)
    noise_ceiling_percent: float = Field(default=20, ge=1, le=50, allow_inf_nan=False)


def _staffed(iso: str, contract: Contract) -> bool:
    t = datetime.fromisoformat(iso).astimezone(ZoneInfo(contract.time_zone))
    return t.weekday() < 5 and contract.staffed[0] <= t.hour * 60 + t.minute < contract.staffed[1]


def _worst_rate(n: int) -> float:
    """With no incident in n cases, the highest incident rate still plausible at 95%, in percent."""
    return 100 * (1 - 0.05 ** (1 / n)) if n else 100


def _fill(types: list[dict], capacity: int) -> set[str]:
    """0/1 knapsack in whole minutes: the set of types that recovers most within the hours."""
    best: list[tuple[int, tuple[str, ...]]] = [(0, ())] * (capacity + 1)
    for t in types:
        for room in range(capacity, t["cost"] - 1, -1):
            value, chosen = best[room - t["cost"]]
            if value + t["gain"] > best[room][0]:
                best[room] = (value + t["gain"], (*chosen, t["alert_type"]))
    return set(best[capacity][1])


def _stop(n: int, total: int, incidents: int, critical: bool, s: Settings) -> dict:
    worst = _worst_rate(n)
    if incidents:
        why = f"{incidents} of {total} cases {'was a real incident' if incidents == 1 else 'were real incidents'}."
    elif critical:
        why = "It raises critical alerts, and those cannot wait for a daily list."
    elif worst > s.noise_ceiling_percent:
        why = f"No incident in {n} cases, but the true rate could still be {worst:.0f}%. " \
              f"Your limit is {s.noise_ceiling_percent:g}%."
    else:
        why = f"No incident in {n} cases, so the rate is very likely under {worst:.0f}%. " \
              "Read them once a day in one list, with no case for each."
    return {"key": "stop", "allowed": not incidents and not critical and worst <= s.noise_ceiling_percent,
            "why": why, "saves": 0}


def _contain(name: str, group: list[tuple[Case, Ruling]], contract: Contract, s: Settings) -> dict:
    action = contract.containment.get(name)
    out = {"key": "contain", "allowed": False, "saves": 0}
    if not action:
        return {**out, "why": "The contract lists no safe action for this type."}
    free = [(c, r) for c, r in group if c.asset_class not in contract.never_contain]
    if not free:
        return {**out, "why": f"Every asset here is a {group[0][0].asset_class}, which nobody may contain without us."}
    saved = sum(max(0, r.contained_minutes - action["minutes"]) for _, r in free
                if r.incident and r.contained_minutes is not None)
    wrong = sum(not r.incident and r.escalate is not None for _, r in free)
    would = f"would have meant {wrong} false alarm{'' if wrong == 1 else 's'} acted on"
    if not saved:
        return {**out, "why": "No incident waited for us to contain it."}
    if wrong > s.false_containments:
        return {**out, "saves": saved, "why": f"Letting them {action['action']} {would}. Your limit is "
                                              f"{s.false_containments}."}
    return {**out, "allowed": True, "saves": saved,
            "why": f"Letting them {action['action']} at once removes {duration(saved)} of waiting for us, and {would}."}


def _take_back(group: list[tuple[Case, Ruling]], lost: int, cost: int, contract: Contract, s: Settings) -> dict:
    hours = cost / 60 / WEEKS_A_MONTH
    out = {"key": "take_back", "allowed": False, "saves": lost, "hours_per_week": round(hours, 1)}
    if not lost:
        return {**out, "why": "No incident waited past the contract limit, so there is nothing to win back."}
    night = sum(r.incident and r.started_at is not None and not _staffed(r.started_at, contract) for _, r in group)
    if night and not s.after_hours_cover:
        return {**out, "why": f"{night} incident{'' if night == 1 else 's'} began outside our staffed hours, "
                              "and we have no cover then."}
    return {**out, "allowed": True,
            "why": f"Incidents waited {duration(lost)} past the limit. Doing it ourselves needs {hours:.1f} h a week."}


def decide(cases: dict[str, Case], ruled: list[Ruling], contract: Contract, s: Settings) -> dict:
    groups = defaultdict(list)
    for r in ruled:
        groups[r.alert_type].append((cases[r.id], r))
    if len(groups) > MAX_TYPES:
        raise InputError(f"Monthly report: more than {MAX_TYPES} alert types")

    rows = []
    for name, group in groups.items():
        # A case with a hole in its record is not evidence for a change.
        proven = [(c, r) for c, r in group if r.outcome != "cannot_prove"]
        incidents = [r for _, r in proven if r.incident]
        # An incident is an incident, even when its times cannot be proven.
        real = sum(r.incident for _, r in group)
        lost = sum(r.over_minutes for r in incidents)
        cost = math.ceil(len(group) * s.minutes_per_case * (100 - s.automation_percent) / 100)
        rows.append({
            "alert_type": name, "cases": len(group), "incidents": real,
            "missed": sum(r.outcome in ("contest", "agreed_missed") for _, r in proven),
            "their_late": lost,
            "our_late": sum(max(0, (r.contained_minutes or 0) - contract.contain_minutes) for r in incidents),
            "cost": cost,
            "options": [_stop(len(proven), len(group), real, any("critical" in (c.severity, r.severity) for c, r in group), s),
                        _contain(name, proven, contract, s) if proven else
                        {"key": "contain", "allowed": False, "saves": 0, "why": "No case here can be proven."},
                        _take_back(proven, lost, cost, contract, s)]})

    capacity = int(s.hours_per_week * 60 * WEEKS_A_MONTH)
    wanting = []
    for row in rows:
        stop, contain, back = row["options"]
        gain = back["saves"] - (contain["saves"] if contain["allowed"] else 0)
        if back["allowed"] and gain > 0 and not stop["allowed"]:
            wanting.append({"alert_type": row["alert_type"], "cost": row["cost"], "gain": gain})
    taken = _fill(wanting, capacity)
    needed, used = sum(w["cost"] for w in wanting), sum(w["cost"] for w in wanting if w["alert_type"] in taken)

    for row in rows:
        stop, contain, back = row["options"]
        short = row["alert_type"] in {w["alert_type"] for w in wanting} - taken
        if short:
            back["allowed"] = False
            back["why"] += (f" You have {s.hours_per_week:g} h." if row["cost"] > capacity else
                            f" Your {s.hours_per_week:g} h recover more on other alert types.")
        if stop["allowed"]:
            row.update(advice="stop", because=stop["why"], saves=0)
        elif row["alert_type"] in taken:
            row.update(advice="take_back", because=back["why"], saves=back["saves"])
        elif contain["allowed"]:
            row.update(advice="contain", because=contain["why"], saves=contain["saves"])
        elif row["missed"]:
            blocked = f" {back['why']}" if back["saves"] else ""
            row.update(advice="correct", saves=0,
                       because=f"{row['missed']} of {row['cases']} cases missed the contract.{blocked}")
        else:
            row.update(advice="keep", saves=0, because=stop["why"] if not row["incidents"] else
                       "Every case that can be proven was in time." +
                       (f" {contain['why']}" if contain["saves"] else ""))
    order = {"take_back": 0, "contain": 1, "correct": 2, "stop": 3, "keep": 4}
    rows.sort(key=lambda r: (order[r["advice"]], -r["saves"], r["alert_type"]))
    return {"types": rows, "hours_free": s.hours_per_week,
            "hours_used": round(used / 60 / WEEKS_A_MONTH, 1), "hours_wanted": round(needed / 60 / WEEKS_A_MONTH, 1),
            "recovered": sum(r["saves"] for r in rows)}
