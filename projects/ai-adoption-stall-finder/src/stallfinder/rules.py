"""Where AI use has stalled and the first broken link behind it. A later fix is wasted until the earlier one is done."""
from collections import Counter
from math import ceil

from .loader import Data, Use, Workflow
from .plan import ACTIONS, cost

LINKS = {
    "allowed": "Data rule",
    "access": "Access",
    "skill": "Skill",
    "job": "Real task",
    "worth": "Time saved",
    "backing": "Backing",
}
SMALLEST_GROUP = 5
COUNT = {4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight"}


def pct(part: int, whole: int) -> int:
    return round(100 * part / whole) if whole else 0


def num(x: float) -> str:
    return f"{x:.1f}".rstrip("0").rstrip(".")


def are(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def has_habit(uses: list[Use], last: int) -> bool:
    """Active in three of the four weeks that end with week `last`."""
    return len({u.week for u in uses if last - 4 < u.week <= last and u.days > 0}) >= 3


def link(key: str, status: str, evidence: str) -> dict:
    return {"key": key, "label": LINKS[key], "status": status, "evidence": evidence}


def helper_task(data: Data, members: list[str], same_function: list[str]) -> tuple[Workflow, str] | None:
    """A timed task that already saves minutes: in this group first, else in the same function at another site."""
    for pool, where in ((members, "in this group"), (same_function, "in the same function at another site")):
        runs = Counter()
        for p in pool:
            for u in data.usage.get(p, []):
                w = data.workflows.get(u.workflow)
                if w and w.timed and w.saved > 0:
                    runs[u.workflow] += u.runs
        if runs:
            return data.workflows[max(sorted(runs), key=runs.__getitem__)], where
    return None


def examine(data: Data, gid: str, members: list[str], peers: list[str], assumed: set[str], goal: int) -> dict:
    facts = data.groups[gid]
    last = data.weeks - 1
    uses = {p: data.usage.get(p, []) for p in members}
    n = len(members)
    habit_set = {p for p in members if has_habit(uses[p], last)}
    habit = len(habit_set)
    before = sum(has_habit(uses[p], last - 4) for p in members) if data.weeks >= 8 else None
    tried = [p for p in members if any(u.days for u in uses[p])]
    licensed = [p for p in members if data.people[p].licensed]
    passed = [p for p in licensed if data.people[p].passed]
    others = [p for p in licensed if not data.people[p].passed]
    attended = sum(data.people[p].attended for p in licensed)
    stopped = {p for p in members if any(u.blocked for u in uses[p] if u.week > last - 4)}
    blocks = sum(u.blocked for p in stopped for u in uses[p] if u.week > last - 4)

    links, fixes = [], {}

    blocked_note = (f"{are(len(stopped), 'person was', 'people were')} stopped "
                    f"{are(blocks, 'time', 'times')} in four weeks")
    if facts["controlled"] and not facts["approved_tool"]:
        tail = f" {blocked_note} for putting it in anyway." if stopped else ""
        links.append(link("allowed", "broken", f"They work with controlled data and no tool is approved for it.{tail}"))
        fixes["allowed"] = ["approve"]
    elif len(stopped) >= 3 and 4 * len(stopped) >= len(tried):
        label = "an approved tool" if facts["controlled"] else "open data"
        links.append(link("allowed", "broken", f"The list says {label}, but {blocked_note}. "
                                               f"That is {len(stopped)} of the {len(tried)} who tried it."))
        fixes["allowed"] = ["label"]
    else:
        kind = "The tool is approved for their controlled data" if facts["controlled"] else "They work with open data"
        links.append(link("allowed", "ok", f"{kind}, and blocked prompts are rare."))

    fixes["access"] = []
    if 10 * len(licensed) < 7 * n:
        fixes["access"].append("licences")
    if not facts["access_at_work"]:
        fixes["access"].append("access")
    where = "can" if facts["access_at_work"] else "cannot"
    links.append(link("access", "broken" if fixes["access"] else "ok",
                      f"{len(licensed)} of {n} have a licence. They {where} open the tool where the work is done."))

    fixes["skill"] = ["workshop"]
    seen = f"{len(passed)} of {len(licensed)} licensed people passed the hands-on check ({attended} attended training)."
    rate_passed = pct(len(habit_set & set(passed)), len(passed))
    rate_others = pct(len(habit_set & set(others)), len(others))
    compared = len(passed) >= 5 and len(others) >= 5
    contrast = f" {rate_passed}% of them use it weekly, against {rate_others}% of the others."
    if not licensed:
        links.append(link("skill", "unknown", "Nobody has a licence yet, so skill cannot be judged."))
    elif 10 * len(passed) >= 6 * len(licensed):
        links.append(link("skill", "ok", seen + (contrast if compared else "")))
    elif compared and rate_passed - rate_others < 10:
        links.append(link("skill", "ok", seen + contrast + " Training is low, but it is not what separates them."))
    else:
        links.append(link("skill", "broken", seen + (contrast if compared else "")))

    fixes["job"] = ["job"]
    recent = [u for p in members for u in uses[p] if u.week > last - 8]
    on_task = [p for p in tried if any(u.workflow and u.runs and u.week > last - 8 for u in uses[p])]
    if len(tried) < SMALLEST_GROUP:
        links.append(link("job", "unknown", f"Only {are(len(tried), 'person has', 'people have')} tried it. "
                                            "Too few to judge the fit."))
    else:
        links.append(link("job", "ok" if 10 * len(on_task) >= 4 * len(tried) else "broken",
                          f"{len(on_task)} of the {len(tried)} who tried it used it for a named task "
                          f"in the last {COUNT[min(8, data.weeks)]} weeks."))

    fixes["worth"] = ["replace"]
    runs = Counter()
    for u in recent:
        if u.workflow:
            runs[u.workflow] += u.runs
    main = data.workflows[max(sorted(runs), key=runs.__getitem__)] if any(runs.values()) else None
    if main is None:
        links.append(link("worth", "unknown", "No named task to time yet."))
    elif not main.timed:
        links.append(link("worth", "unknown", f"{main.name} was timed {are(main.samples, 'time', 'times')}. "
                                              "Five are needed before its minutes count."))
    else:
        verdict = (f"{num(main.saved)} minutes shorter" if main.saved > 0 else
                   f"{num(-main.saved)} minutes longer" if main.saved < 0 else "no shorter")
        links.append(link("worth", "ok" if main.saved > 0 else "broken",
                          f"{main.name}: {num(main.before)} minutes before, {num(main.with_ai)} with AI and "
                          f"{num(main.check)} to check. That is {verdict}."))

    present = {"manager": facts["manager_expects"], "champion": facts["champion"]}
    fixes["backing"] = [action for action, ok in present.items() if not ok]
    links.append(link("backing", "broken" if fixes["backing"] else "ok",
                      f"The manager {'has' if facts['manager_expects'] else 'has not'} said what is expected. "
                      f"There is {'a' if facts['champion'] else 'no'} champion in the group."))

    for x in links:
        if x["key"] in assumed and x["status"] == "broken":
            x["status"] = "assumed"
    broken = [x["key"] for x in links if x["status"] == "broken"]

    at_goal = 100 * habit >= goal * n
    change = None if before is None else 100 * (habit - before) / n
    if "allowed" in broken and at_goal:
        state = "unsafe"
    elif at_goal:
        state = "slipping" if change is not None and change <= -10 else "working"
    elif change is None:
        state = "early"
    else:
        state = "growing" if change >= 5 else "stalled"

    needed = {"unsafe": ["allowed"], "stalled": broken, "slipping": broken}.get(state, [])
    # A group that is growing on data it may not use is not left alone.
    if state in ("growing", "early") and "allowed" in broken:
        state, needed = "unsafe", ["allowed"]
    task = helper_task(data, members, peers)
    untrained = n - len(passed)
    detail = {
        "licences": f"{n - len(licensed)} people have none.",
        "workshop": f"{untrained} people have not passed the check, in sessions of 20.",
        "job": (f"Start from {task[0].name}: it saves {num(task[0].saved)} minutes each time {task[1]}." if task
                else "No timed task saves minutes in this function yet, so pick one and time it."),
        "replace": f"{main.name} costs more time than it saves." if main else "",
    }
    steps = [step(a, untrained, detail.get(a, "")) for k in needed for a in fixes[k]]
    held = any(x["status"] == "assumed" for x in links)
    if state in ("stalled", "slipping") and not steps and not held:
        steps = [step("listen", 0, "All six links hold on paper, so the files do not show the cause.")]

    minutes = claimed = 0.0
    for u in recent:
        w = data.workflows.get(u.workflow)
        if w and u.week > last - 4:
            if w.timed:
                minutes += u.runs * w.saved
            else:
                claimed += u.runs * w.saved
    idle = sum(1 for p in licensed if not any(u.days and u.week > last - 8 for u in uses[p]))
    first = needed[0] if needed else None
    return {
        "id": gid, "name": f"{facts['site']} {facts['function']}", "site": facts["site"], "function": facts["function"],
        "people": n, "habit": habit, "habit_before": before, "licensed": len(licensed), "passed": len(passed),
        "tried": len(tried), "idle": idle, "state": state, "links": links, "first_break": first, "steps": steps,
        "assumed": held, "hours": minutes / 240, "claimed": claimed / 240,
        "workshop": booked_workshop(facts["workshop_booked"], state, first, links, untrained),
    }


def step(action: str, people: int, detail: str) -> dict:
    hours, days, weeks = cost(action, people)
    return {"action": action, "link": ACTIONS[action][0], "title": ACTIONS[action][1], "detail": detail,
            "hours": hours, "days": days, "weeks": weeks}


def booked_workshop(booked: bool, state: str, first: str | None, links: list[dict], untrained: int) -> dict | None:
    if not booked:
        return None
    hours, days, _ = cost("workshop", untrained)
    skill = next(x for x in links if x["key"] == "skill")
    earlier = next((x for x in links if x["status"] == "broken"), None)
    if first == "skill" or (state == "early" and earlier is skill):
        verdict, why = "keep", "Skill is the first thing missing here."
    elif earlier and earlier is not skill:
        verdict, why = "hold", f"{earlier['label']} breaks first. " + (
            "Teach after it is fixed." if skill["status"] == "broken" else "Training is not what is missing.")
    elif state in ("working", "growing"):
        verdict, why = "hold", "Use is at the goal or rising without it."
    else:
        verdict, why = "hold", "Training is not what is missing, so a workshop repeats what they know."
    return {"verdict": verdict, "why": why, "hours": hours, "days": days}


def check_idea(group: dict, action: str) -> dict:
    """Judges one action for one group before it is booked."""
    target = ACTIONS[action][0]
    states = {x["key"]: x for x in group["links"]}
    broken = [x for x in group["links"] if x["status"] == "broken"]
    if not target:
        if broken:
            return {"verdict": "not_the_break", "reason": f"The files already show the cause. {broken[0]['evidence']}"}
        return {"verdict": "right", "reason": "No link is broken on paper. Watching the work is how to find out."}
    x = states[target]
    first = broken[0] if broken else None
    if x["status"] == "assumed":
        return {"verdict": "not_the_break", "reason": f"You assumed {x['label'].lower()} is fixed already."}
    if x["status"] == "ok":
        return {"verdict": "not_the_break", "reason": f"{x['label']} already holds. {x['evidence']}"
                + (f" The first thing to fix is: {first['label'].lower()}." if first else "")}
    if first and first is not x and list(LINKS).index(first["key"]) < list(LINKS).index(target):
        return {"verdict": "too_early", "reason": f"{first['label']} is broken before it. {first['evidence']}"}
    if x["status"] == "unknown":
        return {"verdict": "unknown", "reason": f"The files cannot tell. {x['evidence']}"}
    if group["state"] in ("working", "growing"):
        return {"verdict": "not_the_break", "reason": "Use is at the goal or rising. Spend the time elsewhere."}
    planned = {s["action"] for s in group["steps"]}
    if planned and action not in planned:
        other = next((s["title"] for s in group["steps"] if s["link"] == target), "")
        return {"verdict": "not_the_break", "reason": f"{x['label']} is broken, but this does not repair it. "
                                                     f"Instead: {other.lower()}. {x['evidence']}"}
    return {"verdict": "right", "reason": f"{x['label']} is the first break. {x['evidence']}"}


def diagnose(data: Data, assume: dict[str, list[str]], goal: int) -> dict:
    members: dict[str, list[str]] = {g: [] for g in data.groups}
    for pid, p in data.people.items():
        members[p.group].append(pid)
    shown = {g: m for g, m in members.items() if len(m) >= SMALLEST_GROUP}
    small = [m for m in members.values() if len(m) < SMALLEST_GROUP]
    groups = []
    for gid, m in shown.items():
        function = gid.split("|")[1]
        peers = [p for g, ps in shown.items() if g != gid and g.split("|")[1] == function for p in ps]
        groups.append(examine(data, gid, m, peers, set(assume.get(gid, [])), goal))

    models = [g for g in groups if g["state"] == "working" and g["hours"] > 0 and g["habit"]]
    everyone = sum(g["habit"] for g in models)
    for g in groups:
        same = [m for m in models if m["function"].casefold() == g["function"].casefold()]
        extra = max(0, ceil(goal * g["people"] / 100) - g["habit"])
        if g["state"] == "slipping":
            extra = g["habit_before"] - g["habit"]
        if g["state"] == "unsafe":
            extra = 0
        if same:
            each = sum(m["hours"] for m in same) / sum(m["habit"] for m in same)
            like = " and ".join(m["name"] for m in same)
        elif g["habit"] >= SMALLEST_GROUP and g["hours"] > 0:
            each, like = g["hours"] / g["habit"], "this group"
        elif models:
            each, like = sum(m["hours"] for m in models) / everyone, "the groups at the goal"
        else:
            each, like = 0.0, ""
        if g["steps"] and g["steps"][0]["action"] == "listen":
            each = 0.0
        g["room"] = {"people": extra, "hours": round(extra * each, 1), "each": round(each, 2), "like": like}
        for s in g["steps"]:
            if s["action"] == "licences":
                spare = sum(o["idle"] for o in groups if o is not g)
                s["detail"] += f" {are(spare, 'licence sits', 'licences sit')} idle in other groups."
    order = {"unsafe": 0, "stalled": 1, "slipping": 1, "early": 2, "growing": 3, "working": 4}
    groups.sort(key=lambda g: (order[g["state"]], -g["room"]["hours"], -g["room"]["people"], g["name"]))
    return {"groups": groups, "hidden": {"groups": len(small), "people": sum(map(len, small))},
            "hours": {"timed": sum(g["hours"] for g in groups), "claimed": sum(g["claimed"] for g in groups)}}
