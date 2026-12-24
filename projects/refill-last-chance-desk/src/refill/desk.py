"""From the files to one answer. Nothing is kept between requests."""
from datetime import timedelta
from pathlib import Path

from . import load, pdc
from .load import MEASURES, InputError
from .pdc import ALL_RULES, Rules
from .plan import WATCH, Row, plan

SAMPLE = Path(__file__).parent / "sample"


def sample() -> dict:
    return {
        **{k: (SAMPLE / f"{k}.csv").read_text() for k in ("claims", "members", "stays", "client")},
        "today": "2026-10-12", "per_day": 4, "lead": 2, "goals": {"statin": 80, "ras": 80, "diabetes": 80},
    }


def read(q: dict):
    today = load.day(q["today"], "Today", 1)
    if not 2000 <= today.year <= 2099:
        raise InputError("Today must be a date from 2000 to 2099.")
    courses, notes = load.load(q["claims"], q["members"], q["stays"], today.year, today)
    return today, courses, notes


def answer(q: dict) -> dict:
    today, courses, notes = read(q)
    rows = [Row(c, pdc.outlook(c, today)) for c in courses]
    p = plan(rows, q["per_day"], q["lead"], today)
    ours, usual = p["ours"], p["usual"]
    saved = {(r.course.member, r.course.measure) for r in ours["saved"]}
    week_end = today + timedelta(days=6 - today.weekday())

    measures = []
    for m, name in MEASURES.items():
        group = [r.look for r in rows if r.course.measure == m and r.look.status != "out"]
        if not group:
            continue
        n = {s: sum(x.status == s for x in group) for s in ("secured", "open", "lost")}
        goal = q["goals"].get(m, 80)
        needed = -(-goal * len(group) // 100)
        measures.append({"id": m, "name": name, "members": len(group), **n, "goal": goal,
                         "best": 100 * (n["secured"] + n["open"]) / len(group),
                         "needed": max(0, needed - n["secured"]), "reachable": n["secured"] + n["open"] >= needed,
                         "saved": sum(1 for _, x in saved if x == m)})
    calls = []
    for member, rs in p["opens"].items():
        rs.sort(key=lambda r: r.look.last_refill)
        last = p["deadline"][member]
        calls.append({"member": member, "call_on": ours["when"].get(member), "call_by": last - timedelta(days=q["lead"]),
                      "last_refill": last, "soon": member in p["soon"], "measures": [row_json(r, saved) for r in rs]})
    calls.sort(key=lambda c: (c["last_refill"], c["call_on"] is None, c["member"]))
    looks = [r.look for r in rows]
    edge = today + timedelta(days=WATCH)
    urgent = {(r.course.member, r.course.measure) for r in rows if r.look.status == "open" and r.look.last_refill <= edge}
    reach = lambda x: len(urgent & {(r.course.member, r.course.measure) for r in x["saved"]})
    # Both of these sit on the wrong side of a list that is cut at "under 80% today".
    under_but_lost = sum(x.status == "lost" and x.pdc < pdc.GOAL for x in looks)
    over_but_open = sum(x.status == "open" and x.pdc >= pdc.GOAL and x.last_refill <= edge for x in looks)
    return {
        "today": today, "week_end": week_end, "measures": measures, "calls": calls, "notes": notes,
        "others": [row_json(r, saved) for r in sorted(rows, key=lambda r: r.course.member) if r.look.status != "open"],
        "totals": {
            "members": len({r.course.member for r in rows}), "to_call": len(p["soon"]),
            "open": sum(x.status == "open" for x in looks), "secured": sum(x.status == "secured" for x in looks),
            "lost": sum(x.status == "lost" for x in looks), "out": sum(x.status == "out" for x in looks),
            "this_week": sum(c["last_refill"] <= week_end for c in calls),
            "under_but_lost": under_but_lost, "over_but_open": over_but_open,
            "urgent": len(urgent), "watch_days": WATCH,
            "ours": {"reached": reach(ours), "calls": ours["calls"], "wasted": ours["wasted"]},
            "usual": {"reached": reach(usual), "calls": usual["calls"], "wasted": usual["wasted"]},
        },
        "client": tie_out(courses, load.client_numbers(q["client"]), today),
    }


def row_json(r: Row, saved: set) -> dict:
    x = r.look
    return {"member": r.course.member, "measure": r.course.measure, "name": MEASURES[r.course.measure],
            "status": x.status, "why": x.why, "pdc": x.pdc, "best": x.best, "worst": x.worst, "missed": x.missed,
            "allowed": x.allowed, "runs_out": x.runs_out, "last_refill": x.last_refill, "one_fill_90": x.one_fill_90,
            "in_time": (r.course.member, r.course.measure) in saved}


CAUSE = {
    "overlap": "Early refills overlap instead of following on from the last bottle",
    "hospital": "Hospital days are counted as missed days",
    "reversal": "Reversed claims are counted as fills",
}


def tie_out(courses, theirs: dict, today) -> dict | None:
    if not theirs:
        return None
    by = {(c.member, c.measure): c for c in courses}
    out, same, absent, groups = [], 0, [], {}
    for (member, measure), value in theirs.items():
        c = by.get((member, measure))
        if c is None:
            absent.append(f"{member} ({measure})")
            continue
        e = pdc.explain(c, today, value)
        if e["cause"] == "same":
            same += 1
            continue
        off, skip = e.get("off", []), ""
        if e["cause"] == "rules":
            text = ". ".join(CAUSE[r] for r in off) + "."
            if e["also"]:
                text += " Another mix of rules gives the same number, so confirm it."
            key = " + ".join(CAUSE[r] for r in off)
        elif e["cause"] == "fill":
            f = e["fill"]
            text = f"The number fits if their file lacks the {f.drug} fill of {f.day:%Y-%m-%d} (prescription {f.rx})."
            if n := len(e["also"]):
                text += f" Leaving out {'another fill' if n == 1 else f'one of {n} other fills'} fits too, so confirm it."
            skip = fill_id(f)
            key = "One fill is missing in their file"
        else:
            text = "No mix of these rules and no single missing fill gives this number. Ask for the member's fill list."
            key = "Not explained"
        groups[key] = groups.get(key, 0) + 1
        out.append({"member": member, "measure": measure, "name": MEASURES[measure], "theirs": value, "ours": e["ours"],
                    "cause": e["cause"], "off": off, "skip": skip, "text": text,
                    "flips": (value >= pdc.GOAL) != (e["ours"] >= pdc.GOAL)})
    out.sort(key=lambda x: (not x["flips"], x["cause"] != "unknown", x["member"]))
    return {"rows": out, "same": same, "compared": same + len(out), "absent": absent,
            "groups": sorted(groups.items(), key=lambda g: -g[1])}


def fill_id(f) -> str:
    return f"{f.rx} {f.day}"


def timeline(q: dict, member: str, measure: str, off: list[str], skip: str = "") -> dict:
    today, courses, _ = read(q)
    c = next((c for c in courses if (c.member, c.measure) == (member, measure)), None)
    if c is None:
        raise InputError(f"No {measure} fills for {member} in these files.")
    out = {"member": member, "measure": measure, "name": MEASURES[measure], "today": today, "end": c.end,
           "last_refill": pdc.outlook(c, today).last_refill, "goal": pdc.GOAL, "views": []}
    theirs = c
    for f in c.fills:
        if skip and fill_id(f) == skip:
            theirs = pdc.lacking(c, f)
    counts = [("Our count", c, Rules())]
    if off or theirs is not c:
        counts.append(("Their count", theirs, Rules().without(off)))
    for name, course, rules in counts:
        k = pdc.count(course, rules)
        if k is None:
            continue
        covered = [{"from": k.date(a), "to": k.date(b)} for a, b in runs(k.covered)]
        out["views"].append({
            "name": name, "first": k.first, "pdc": pdc.to_date(k, today), "covered": covered,
            "hospital": [{"from": k.date(a), "to": k.date(b)} for a, b in runs(k.hospital)],
            "gaps": [{"from": k.date(a), "to": k.date(b)} for a, b in runs(k.counted & ~k.covered & pdc.span(0, k.bit(today) - 1))],
            "fills": [{"rx": f.rx, "drug": f.drug, "day": f.day, "supply": f.supply, "from": k.date(a), "to": k.date(b)}
                      for f, a, b in k.shifted],
        })
    out["reversed"] = [{"rx": f.rx, "drug": f.drug, "day": f.day, "supply": f.supply} for f in c.fills if f.reversed]
    out["projection"] = pdc.projection(c, today)
    return out


def runs(bits: int) -> list[tuple[int, int]]:
    out, i = [], 0
    while bits >> i:
        rest = bits >> i
        i += (rest & -rest).bit_length() - 1
        rest = bits >> i
        n = (~rest & (rest + 1)).bit_length() - 1
        out.append((i, i + n - 1))
        i += n
    return out


assert set(CAUSE) == set(ALL_RULES)
