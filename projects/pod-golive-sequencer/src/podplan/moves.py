"""The moves a technical lead really has, tried one by one and in pairs on the full plan."""
from .plan import PlanError, workdays
from .schedule import schedule

HANDOVER_HOURS = 4
RETEST_SHARE = 0.25
MAX_TRIES = 700
MAX_WORK = 20000  # moves tried times tasks in the plan, so a large plan still answers in seconds
MAX_MOVES = 20


def _find(rows, key, what):
    row = next((r for r in rows if r["id"] == key), None)
    if row is None:
        raise PlanError(f"This move names the {what} {str(key)[:40]}, which is not in the plan any more.")
    return row


def _ancestors(tasks, key):
    after = {t["id"]: t["after"] for t in tasks}
    seen, stack = set(), [key]
    while stack:
        for a in after[stack.pop()]:
            if a not in seen:
                seen.add(a)
                stack.append(a)
    return seen


def apply_moves(plan, moves):
    if len(moves) > MAX_MOVES:
        raise PlanError(f"At most {MAX_MOVES} moves can be applied to one plan.")
    # Rows are copied, lists inside them are replaced and never changed in place.
    plan = {k: [dict(r) for r in v] if v and isinstance(v[0], dict) else v for k, v in plan.items()}
    for m in moves:
        if not isinstance(m, dict) or m.get("type") not in _APPLY:
            raise PlanError("This move is not one the app knows.")
        if not all(isinstance(m.get(k), str) for k in _NEEDS[m["type"]]):
            raise PlanError("This move does not say what it moves.")
        _APPLY[m["type"]](plan, m)
    return plan


def _before(plan, m):
    tasks = plan["tasks"]
    task, other = _find(tasks, m["task"], "task"), _find(tasks, m["other"], "task")
    first = _ancestors(tasks, task["id"]) | {task["id"]}
    if other["id"] in first:
        raise PlanError(f"\"{task['name']}\" needs \"{other['name']}\" first, so it cannot go before it.")
    at = tasks.index(other)
    # What the task itself waits for has to move up with it, or it would still wait.
    lifted = [t for t in tasks[at:] if t["id"] in first]
    plan["tasks"] = tasks[:at] + lifted + [t for t in tasks[at:] if t["id"] not in first]


def _assign(plan, m):
    task, person = _find(plan["tasks"], m["task"], "task"), _find(plan["people"], m["person"], "person")
    if task["skill"] not in person["skills"]:
        raise PlanError(f"{person['name']} does not have the skill {task['skill']}.")
    if task["person"] == person["id"]:
        raise PlanError(f"{person['name']} already has \"{task['name']}\".")
    task["person"] = person["id"]
    task["hours"] += HANDOVER_HOURS


def _spec(plan, m):
    task = _find(plan["tasks"], m["task"], "task")
    if not task["feed"] or not task["from_spec"]:
        raise PlanError(f"\"{task['name']}\" cannot be built from the file spec.")
    key = task["id"] + "-retest"
    while any(t["id"] == key for t in plan["tasks"]):
        key += "x"
    retest = {**task, "id": key, "name": f"Retest: {task['name']}"[:80], "hours": round(task["hours"] * RETEST_SHARE, 2),
              "after": [task["id"]], "from_spec": False, "real_data": False}
    task["built_for"], task["feed"], task["from_spec"] = task["feed"], None, False
    audits = [t for t in plan["tasks"] if t["real_data"] and task["id"] in _ancestors(plan["tasks"], t["id"])]
    for t in audits:
        t["after"] = t["after"] + [key]
    plan["tasks"].insert(plan["tasks"].index(task) + 1, retest)


def _drop(plan, m):
    feed = _find(plan["feeds"], m["feed"], "partner file")
    if feed["required"]:
        raise PlanError(f"\"{feed['name']}\" is marked as required for go-live, so it cannot be left out.")
    gone = {t["id"]: t["after"] for t in plan["tasks"] if feed["id"] in (t["feed"], t.get("built_for"))}
    keep = [t for t in plan["tasks"] if t["id"] not in gone]
    if not any(t["implementation"] == feed["implementation"] for t in keep):
        raise PlanError(f"Without \"{feed['name']}\" no work is left for this go-live.")

    def through(after):
        out = []
        for a in after:
            out += through(gone[a]) if a in gone else [a]
        return list(dict.fromkeys(out))

    for t in keep:
        t["after"] = through(t["after"])
    plan["tasks"], feed["left_out"] = keep, True


_APPLY = {"before": _before, "assign": _assign, "spec": _spec, "drop": _drop}
_NEEDS = {"before": ("task", "other"), "assign": ("task", "person"), "spec": ("task",), "drop": ("feed",)}


def describe(plan, m):
    """One line of plain words. `plan` is the plan the move is applied to."""
    name = {t["id"]: t["name"] for t in plan["tasks"]}
    if m["type"] == "before":
        return f"Do \"{name[m['task']]}\" before \"{name[m['other']]}\""
    if m["type"] == "assign":
        who = _find(plan["people"], m["person"], "person")["name"]
        return f"Give \"{name[m['task']]}\" to {who} (+{HANDOVER_HOURS} h handover)"
    if m["type"] == "spec":
        hours = _find(plan["tasks"], m["task"], "task")["hours"] * RETEST_SHARE
        return f"Build \"{name[m['task']]}\" from the file spec now, retest on the real file (+{hours:g} h)"
    return f"Go live without \"{_find(plan['feeds'], m['feed'], 'partner file')['name']}\", add it later"


def candidates(plan, result):
    """Moves that touch what holds a late go-live back. Work that holds nothing back is left alone."""
    tasks = {t["id"]: t for t in plan["tasks"]}
    feeds = {f["id"]: f for f in plan["feeds"]}
    out = []
    for impl in result["implementations"].values():
        if not impl["days_late"]:
            continue
        for key in impl["chain"]:
            task, held = tasks[key], result["tasks"][key]["held_by"] or {}
            if held.get("kind") == "person":
                out.append({"type": "before", "task": key, "other": held["task"]})
            for other in result["tasks"][key]["paused_for"]:
                out.append({"type": "before", "task": key, "other": other})
                out += _handovers(plan, tasks[other])
            for f in {task["feed"], task.get("built_for")} - {None}:
                if not feeds[f]["required"]:
                    out.append({"type": "drop", "feed": f})
            if held.get("kind") == "feed" and task["from_spec"]:
                out.append({"type": "spec", "task": key})
            out += _handovers(plan, task)
    return list({tuple(m.items()): m for m in out}.values())


def _handovers(plan, task):
    return [{"type": "assign", "task": task["id"], "person": p["id"]} for p in plan["people"]
            if task["skill"] in p["skills"] and p["id"] != task["person"]]


def _asks_more(after, before):
    """The move adds hours over the SOW or leaves a file out, on top of what the plan already asks for."""
    return after["hours_over"] > before["hours_over"] or len(after["left_out"]) > len(before["left_out"])


def _judge(plan, moves, before):
    after = apply_moves(plan, moves)
    result = schedule(after)
    impls = result["implementations"]
    late = sum(i["days_late"] for i in impls.values())
    newly = [k for k, i in impls.items() if i["days_late"] and not before[k]["days_late"]]
    requests = sum(_asks_more(i, before[k]) for k, i in impls.items())
    extra = sum(i["forecast_hours"] - before[k]["forecast_hours"] for k, i in impls.items())
    tier = "late" if late else "change request" if requests else "holds"
    rank = (("holds", "change request", "late").index(tier), late, len(newly), requests, max(extra, 0), len(moves))
    return {"moves": moves, "tier": tier, "rank": rank, "newly_late": newly, "extra_hours": round(extra, 2),
            "implementations": impls}, after, result


def advise(plan, keep=7):
    base = schedule(plan)
    before = base["implementations"]
    if not any(i["days_late"] for i in before.values()):
        return {"best": None, "options": [], "tried": 0}
    tried, single, pairs = 0, [], []
    most = min(MAX_TRIES, MAX_WORK // len(plan["tasks"]))
    for m in candidates(plan, base)[:most]:
        try:
            single.append(_judge(plan, [m], before))
            tried += 1
        except PlanError:
            continue
    single.sort(key=lambda x: x[0]["rank"])
    # A second move is worth its trouble only when no single one stays inside the contract.
    if single and single[0][0]["tier"] != "holds":
        for option, after, result in single:
            for m in candidates(after, result) if tried < most else []:
                if tried >= most:
                    break
                try:
                    pairs.append(_judge(plan, option["moves"] + [m], before))
                    tried += 1
                except PlanError:
                    continue
    pairs.sort(key=lambda x: x[0]["rank"])
    better = [x for x in pairs[:1] if x[0]["rank"][:4] < single[0][0]["rank"][:4]]
    ranked = better + single
    options = [x[0] for x in ranked]
    # A move that brings no late date forward is no advice.
    lateness = sum(i["days_late"] for i in before.values())
    best = options[0] if options and sum(i["days_late"] for i in options[0]["implementations"].values()) < lateness \
        else None
    for o in options:
        step, words = plan, []
        for m in o["moves"]:
            words.append(describe(step, m))
            step = apply_moves(step, [m])
        o["words"], o["why"] = words, _why(o, before, best)
        del o["rank"]
    return {"best": best, "options": options[:keep], "tried": tried}


def latest_arrivals(plan):
    """For each file still to come: the last day it can arrive with every go-live kept, None if there is no such day."""
    out = {}
    days = workdays(plan)
    left = MAX_WORK // len(plan["tasks"])
    for n, feed in enumerate(plan["feeds"]):
        if feed["state"] == "accepted" or feed.get("left_out"):
            continue
        out[feed["id"]] = None
        if not any(t["feed"] == feed["id"] for t in plan["tasks"]):
            continue
        for day in days[1:]:
            left -= 1
            if left < 0:
                # Not looked at to the end, so no date is promised.
                out[feed["id"]] = None
                break
            trial = {**plan, "feeds": [*plan["feeds"][:n], {**feed, "expected": str(day)}, *plan["feeds"][n + 1:]]}
            if any(i["days_late"] for i in schedule(trial)["implementations"].values()):
                break
            out[feed["id"]] = str(day)
    return out


def _why(o, before, best):
    late = [f"{i['name']} {i['days_late']} working {'day' if i['days_late'] == 1 else 'days'} late"
            for i in o["implementations"].values() if i["days_late"]]
    needs = []
    for k, i in o["implementations"].items():
        new = [f for f in i["left_out"] if f not in before[k]["left_out"]]
        if new:
            needs.append(f"leaves {', '.join(new)} out of the first release")
        if i["hours_over"] > before[k]["hours_over"]:
            needs.append(f"{i['name']} goes {i['hours_over']:g} h over its SOW")
    if o["newly_late"]:
        names = " and ".join(o["implementations"][k]["name"] for k in o["newly_late"])
        return f"Makes {names} miss its date: {', '.join(late)}."
    if late:
        change = sum(i["days_late"] - before[k]["days_late"] for k, i in o["implementations"].items())
        shifted = any(i["days_late"] != before[k]["days_late"] for k, i in o["implementations"].items())
        word = "Makes it worse" if change > 0 else "Helps, but not enough" if change < 0 \
            else "Only moves the delay to another customer" if shifted else "Changes no date"
        return f"{word}: {', '.join(late)}."
    if needs:
        return f"Every date holds, but it needs a change request: {'; '.join(needs)}."
    if best is not None and o is not best and o["extra_hours"] > best["extra_hours"]:
        return f"Every date holds, for {o['extra_hours'] - best['extra_hours']:g} h more than the first choice."
    if any(i["change_request"] for i in o["implementations"].values()):
        return "Every date holds, with no new change request."
    return "Every date holds, inside scope and SOW hours."
