"""What each fix costs the trainer, and which groups fit in one quarter."""
from math import ceil

ACTIONS = {
    # action: (link it repairs, what it is, lead hours, travel days, weeks)
    "approve": ("allowed", "Get a tool approved for controlled data", 6, 0, 6),
    "label": ("allowed", "Settle which data this group may use", 3, 0, 2),
    "licences": ("access", "Give the group licences", 2, 0, 1),
    "access": ("access", "Put the tool where the work is done", 8, 1, 4),
    "workshop": ("skill", "Run a hands-on workshop", 12, 2, 1),
    "job": ("job", "Fit it to one real task and time it", 10, 1, 2),
    "replace": ("worth", "Stop this use and fix or replace it", 6, 0, 3),
    "manager": ("backing", "Agree the expectation with the manager", 3, 0, 1),
    "champion": ("backing", "Recruit a champion in the group", 5, 0, 2),
    "listen": ("", "Sit with five people and watch the work", 4, 1, 1),
}


def cost(action: str, people: int = 0) -> tuple[int, int, int]:
    """Lead hours, travel days, weeks. A workshop takes 20 people a session, two sessions a day, one day to travel."""
    _, _, hours, days, weeks = ACTIONS[action]
    if action == "workshop":
        sessions = max(1, ceil(people / 20))
        days = 1 + ceil(sessions / 2)
        return 8 + 4 * sessions, days, ceil(days / 5)
    return hours, days, weeks


def total(group: dict) -> tuple[int, int]:
    return sum(s["hours"] for s in group["steps"]), sum(s["days"] for s in group["steps"])


def best(groups: list[dict], hours: int, days: int, score) -> list[dict]:
    """Exact choice: the best score for every spend of hours and days, then the cheapest among the best."""
    states: dict[tuple[int, int], tuple[float, tuple[int, ...]]] = {(0, 0): (0.0, ())}
    for i, g in enumerate(groups):
        h, d = total(g)
        for (uh, ud), (value, picked) in list(states.items()):
            spot = (uh + h, ud + d)
            if spot[0] <= hours and spot[1] <= days:
                new = value + score(g)
                if new > states.get(spot, (-1.0, ()))[0] + 1e-9:
                    states[spot] = (new, (*picked, i))
    top = max(v for v, _ in states.values())
    spend = min(s for s, (v, _) in states.items() if v > top - 1e-9)
    return [groups[i] for i in states[spend][1]]


def calendar(chosen: list[dict], score) -> dict[str, list[dict]]:
    """Earliest week for each step. One trainer: only one group is visited in a week."""
    taken: set[int] = set()
    out = {}
    for g in sorted(chosen, key=lambda g: (g["state"] != "unsafe", -score(g) / max(1, total(g)[0]), g["id"])):
        week, steps = 1, []
        for s in g["steps"]:
            start, away = week, ceil(s["days"] / 5)
            while any(w in taken for w in range(start + s["weeks"] - away, start + s["weeks"])):
                start += 1
            end = start + s["weeks"] - 1
            taken.update(range(end - away + 1, end + 1))
            steps.append({**s, "start": start, "end": end})
            week = end + 1
        out[g["id"]] = steps
    return out


def choose(groups: list[dict], hours: int, days: int, weeks: int, must: set[str], score):
    """Groups that must be in come first, then the best of the rest. Anything that overruns the quarter is dropped."""
    late: dict[str, int] = {}
    while True:
        forced, h, d = [], hours, days
        for g in groups:
            gh, gd = total(g)
            if g["id"] in must and g["id"] not in late and gh <= h and gd <= d:
                forced.append(g)
                h, d = h - gh, d - gd
        rest = [g for g in groups if g["id"] not in must and g["id"] not in late and score(g) > 0]
        chosen = forced + best(rest, h, d, score)
        dates = calendar(chosen, score)
        over = [(g, dates[g["id"]][-1]["end"]) for g in chosen if dates[g["id"]][-1]["end"] > weeks]
        if not over:
            return chosen, dates, late
        # Drop one at a time: removing it can free the week another group was waiting for.
        worst, end = min(over, key=lambda x: (x[0]["id"] in must, score(x[0])))
        late[worst["id"]] = end


def make_plan(groups: list[dict], hours: int, days: int, weeks: int, must: list[str]) -> dict:
    todo = [g for g in groups if g["steps"]]
    timed = any(g["room"]["hours"] for g in todo)

    def score(g: dict) -> float:
        return g["room"]["hours"] if timed else g["room"]["people"]

    unsafe = {g["id"] for g in todo if g["state"] == "unsafe"}
    asked = {g["id"] for g in todo if g["id"] in must}
    chosen, dates, late = choose(todo, hours, days, weeks, unsafe | asked, score)
    free, _, _ = choose(todo, hours, days, weeks, unsafe, score)
    used_h, used_d = (sum(total(g)[i] for g in chosen) for i in (0, 1))
    ids = {g["id"] for g in chosen}
    left = []
    for g in todo:
        if g["id"] in ids:
            continue
        h, d = total(g)
        if g["id"] in late:
            why = f"Would end in week {late[g['id']]}, after the quarter's {weeks} weeks."
        elif not score(g) and g["id"] not in unsafe | asked:
            why = "No cause found yet, so nothing is promised. Watch the work first."
            if g["steps"][0]["action"] != "listen":
                why = "Nothing to gain at this goal."
        else:
            short = []
            if h > hours - used_h:
                short.append(f"{h} hours with {hours - used_h} left")
            if d > days - used_d:
                short.append(f"{d} travel days with {days - used_d} left")
            why = f"Needs {' and '.join(short)}." if short else "Another choice gains more in the same time."
        left.append({"id": g["id"], "name": g["name"], "why": why, "must": g["id"] in asked,
                     "hours": h, "days": d, "gain_hours": round(g["room"]["hours"], 1)})
    order = sorted(chosen, key=lambda g: (dates[g["id"]][0]["start"], dates[g["id"]][-1]["end"], g["id"]))
    return {
        "chosen": [{"id": g["id"], "name": g["name"], "steps": dates[g["id"]], "hours": total(g)[0],
                    "days": total(g)[1], "gain_hours": round(g["room"]["hours"], 1),
                    "gain_people": g["room"]["people"], "must": g["id"] in asked, "unsafe": g["id"] in unsafe}
                   for g in order],
        "left_out": sorted(left, key=lambda x: (not x["must"], -x["gain_hours"])),
        "hours_used": used_h, "days_used": used_d,
        "gain_hours": round(sum(g["room"]["hours"] for g in chosen), 1),
        "gain_people": sum(g["room"]["people"] for g in chosen),
        "price_of_must": round(max(0.0, sum(map(score, free)) - sum(map(score, chosen))), 1),
        "price_unit": "hours a week" if timed else "people",
    }
