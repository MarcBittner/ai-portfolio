"""Score (32 CFR 170.24), conditional status (32 CFR 170.21) and one person's order of work."""
import json
import math
from datetime import timedelta
from pathlib import Path

REQS = json.loads((Path(__file__).parent / "data/requirements.json").read_text())
BY_ID = {r["id"]: r for r in REQS}
SSP = "3.12.4"
FIPS = "3.13.11"
TWO_LEVEL = {"3.5.3", FIPS}
NEVER_ON_PLAN = {"3.1.20", "3.1.22", SSP, "3.10.3", "3.10.4", "3.10.5"}
TOTAL = len(REQS)
NEEDED = math.ceil(TOTAL * 0.8)
CLOSE_DAYS = 180


def cost(rid, state):
    """Points taken off. state: "no" (not met) or "partial" (only 3.5.3 and 3.13.11 have it)."""
    p = BY_ID[rid]["points"]
    if p == "NA":
        return 0
    if p == "3 to 5":
        return 3 if state == "partial" else 5
    return int(p)


def may_wait(rid, state):
    if rid in NEVER_ON_PLAN:
        return False
    c = cost(rid, state)
    return c <= 1 or (rid == FIPS and c == 3)


def score(open_items):
    return TOTAL - sum(cost(r, s) for r, s in open_items.items())


def key(rid):
    return [int(x) for x in rid.split(".")]


def plan(open_items, hours, contract, week, today):
    total_score = score(open_items)
    has_ssp = SSP not in open_items

    must = sorted(
        (r for r, s in open_items.items() if not may_wait(r, s)),
        key=lambda r: (r != SSP, -cost(r, open_items[r]), hours[r], key(r)),
    )
    rest = sorted(
        (r for r, s in open_items.items() if may_wait(r, s)),
        key=lambda r: (hours[r] / cost(r, open_items[r]), key(r)),
    )
    reach, have = [], score({r: open_items[r] for r in rest})
    while have < NEEDED and rest:
        r = rest.pop(0)
        reach.append(r)
        have += cost(r, open_items[r])

    done_hours, running, items = 0, total_score, []
    for group, ids in (("must", must), ("reach", reach), ("later", rest)):
        for r in ids:
            done_hours += hours[r]
            running += cost(r, open_items[r])
            end = today + timedelta(days=math.ceil(done_hours / week * 7))
            items.append(
                {"id": r, "group": group, "state": open_items[r], "points": cost(r, open_items[r]),
                 "hours": hours[r], "done_by": end.isoformat(), "score_after": running}
            )

    before = sum(hours[r] for r in must + reach)
    later = sum(hours[r] for r in rest)
    ready = today + timedelta(days=math.ceil(before / week * 7))
    days_left = (contract - today).days
    enough_now = has_ssp and total_score >= NEEDED and not must
    return {
        "today": today.isoformat(),
        "contract": contract.isoformat(),
        "total": TOTAL,
        "needed": NEEDED,
        "score": total_score if has_ssp else None,
        "open": len(open_items),
        "open_must": len(must),
        "has_ssp": has_ssp,
        "enough_now": enough_now,
        "all_met": not open_items,
        "hours_before": before,
        "hours_later": later,
        "ready": ready.isoformat(),
        "margin_days": (contract - ready).days,
        "week_needed": None if days_left <= 0 else max(1, math.ceil(before * 7 / days_left)),
        "score_ready": score({r: open_items[r] for r in rest}),
        "later_fits": later <= week * CLOSE_DAYS / 7,
        "items": items,
    }
