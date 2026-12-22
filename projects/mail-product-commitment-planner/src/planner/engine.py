"""Schedules each team's work in priority order; every verdict is a rule, not a model."""

from .data import AI_CHECKS, WEEKS

NEEDS_SUPPORT = {"Partner promise", "Paid service"}


def evaluate(plan: dict) -> dict:
    teams = {t["id"]: t for t in plan["teams"]}
    items = {i["id"]: i for i in plan["items"]}
    rate = {k: t["engineers"] * (1 - t["unplanned"] / 100) for k, t in teams.items()}
    queue = {k: [i for i in plan["items"] if i["team"] == k and not i["deferred"]] for k in teams}
    free = dict.fromkeys(teams, 0.0)
    done: dict[str, float] = {}
    why: dict[str, str] = {}

    progressed = True
    while progressed:
        progressed = False
        for key, pending in queue.items():
            if not pending:
                continue
            cur = pending[0]
            if any(n not in done and not items[n]["deferred"] for n in cur["needs"]):
                continue
            pending.pop(0)
            progressed = True
            waits = [n for n in cur["needs"] if n in done and done[n] > free[key]]
            start = max([free[key], *(done[n] for n in waits)])
            if waits:
                last = max(waits, key=done.get)
                why[cur["id"]] = f"Starts late: waits for {items[last]['title']}, which finishes week {done[last]:.1f}"
            done[cur["id"]] = free[key] = start + cur["effort"] / rate[key]

    rows = []
    for i in plan["items"]:
        problems = []
        finish = done.get(i["id"])
        if i["deferred"]:
            status = "Next quarter"
        elif finish is None:
            status = "Blocked"
            problems.append("Dependencies wait on each other")
        else:
            late = finish > i["due"] + 1e-9
            status = "Late" if late else "On time"
            gone = [items[n]["title"] for n in i["needs"] if items[n]["deferred"]]
            if gone:
                status = "Blocked"
                problems.append(f"Needs {', '.join(gone)}, which moved to next quarter")
            if late:
                problems.append(why.get(i["id"]) or f"{teams[i['team']]['name']} has too much work ahead of this")
            if not i["owner"]:
                problems.append("No owner")
            if i["kind"] in NEEDS_SUPPORT and not i["support"]:
                problems.append("No support owner after launch")
            missing = [AI_CHECKS[c] for c, ok in (i["checks"] or {}).items() if not ok]
            if missing:
                problems.append("Not ready to ship: " + "; ".join(missing))
        rows.append({**i, "finish": None if finish is None or i["deferred"] else round(finish, 1),
                     "status": status, "problems": problems})

    load = []
    for k, t in teams.items():
        wanted = sum(i["effort"] for i in plan["items"] if i["team"] == k and not i["deferred"])
        available = round(rate[k] * WEEKS, 1)
        optimistic = t["unplanned"] < t["last_unplanned"] - 2
        load.append({**t, "planned": wanted, "available": available, "over": wanted > available, "optimistic": optimistic})

    live = [r for r in rows if r["status"] != "Next quarter"]
    totals = {
        "late": sum(r["status"] == "Late" for r in live),
        "blocked": sum(r["status"] == "Blocked" for r in live),
        "unowned": sum(not r["owner"] or (r["kind"] in NEEDS_SUPPORT and not r["support"]) for r in live),
        "ai_not_ready": sum(not all((r["checks"] or {}).values()) for r in live),
    }
    return {"items": rows, "teams": load, "totals": totals, "update": update(rows, load)}


def update(rows: list, load: list) -> str:
    live = [r for r in rows if r["status"] != "Next quarter"]
    good = [r for r in live if r["status"] == "On time" and not r["problems"]]
    risk = [r for r in live if r["problems"]]
    moved = [r for r in rows if r["status"] == "Next quarter"]
    out = [f"Quarter plan: {len(good)} of {len(live)} commitments are on time with nothing open.", "", "Risks and decisions needed:"]
    out += [f"- {r['title']} (owner: {r['owner'] or 'nobody'}): {'. '.join(r['problems'])}." for r in risk] or ["- None."]
    hopeful = [t for t in load if t["optimistic"]]
    if hopeful:
        out += ["", "Assumptions to challenge:"]
        out += [f"- {t['name']} plans {t['unplanned']}% unplanned work; last quarter had {t['last_unplanned']}%." for t in hopeful]
    if moved:
        out += ["", "Moved to next quarter: " + ", ".join(r["title"] for r in moved) + "."]
    return "\n".join(out)
