"""Compares the plan before and after a request, and searches for the trades that keep the most dates."""
from datetime import date
from itertools import combinations, zip_longest

from .engine import HORIZON_WEEKS, day_text, listed, plural, run, schedule, workdays
from .model import DISCIPLINES, Plan, Scenario

# Tasks scheduled per search, over all runs. It keeps the largest accepted plan to a few seconds.
SEARCH_TASKS = 24_000


class BadMove(ValueError):
    pass


def as_dict(move) -> dict:
    return move if isinstance(move, dict) else move.model_dump()


def apply_moves(plan: Plan, sc: Scenario, moves) -> Scenario:
    items, people = {i.id: i for i in plan.items}, {p.id: p for p in plan.people}
    for m in map(as_dict, moves):
        if m["kind"] != "coach" and m["item"] not in items:
            raise BadMove(f"{m['item']} is not in the plan.")
        if m["kind"] == "place":
            rest = [i for i in sc.order if i != m["item"]]
            sc = sc.but(order=(*rest[:m["position"]], m["item"], *rest[m["position"]:]))
        elif m["kind"] == "pause":
            if items[m["item"]].state == "asked":
                raise BadMove("The request itself cannot be paused. Say no to it instead.")
            if items[m["item"]].fixed:
                raise BadMove(f"{items[m['item']].title} has a fixed date and cannot be paused.")
            sc = sc.but(paused=sc.paused | {m["item"]})
        elif m["kind"] == "coach":
            if m["mentor"] not in people or m["learner"] not in people or m["mentor"] == m["learner"]:
                raise BadMove("Coaching needs two different people from the team.")
            sc = sc.but(pairings=(*sc.pairings, (m["discipline"], m["mentor"], m["learner"])))
        else:
            sc = sc.but(partners=sc.partners | {(m["item"], m["discipline"])})
    return sc


def request_of(plan: Plan):
    return next((i for i in plan.items if i.state == "asked"), None)


def missed(result: dict) -> list[dict]:
    return [i for i in result["items"] if i["status"] in ("late", "blocked")]


def made_later(before: dict, now: dict) -> list[dict]:
    """The missed dates that are later than they were, so what the change is to blame for."""
    old = {i["id"]: i["late_days"] for i in before["items"]}
    return [i for i in missed(now) if i["id"] in old and i["late_days"] > old[i["id"]]]


def rank(summary: dict, moves=()) -> tuple:
    return (summary["fixed_missed"], summary["broken"] + summary["paused"], summary["days_late"], summary["cost"],
            summary["coaching_hours"], len(moves))


def promises(summary: dict) -> tuple:
    return rank(summary)[:3]


# What a yes costs

def sheet(plan: Plan, before: dict, request) -> dict | None:
    """The sum a capacity spreadsheet does, next to the same sum for the people who can do the work."""
    if not request:
        return None
    due = request.due
    schedule_ = schedule(plan, Scenario.of(plan, with_request=False))
    free = {p.id: sum(h for h, d in zip(schedule_.free[p.id], schedule_.days, strict=True) if d <= due)
            for p in plan.people}
    needed: dict[str, int] = {}
    for t in request.tasks:
        needed[t.discipline] = needed.get(t.discipline, 0) + t.hours + -(-t.hours * plan.approval_percent // 100)
    rows = []
    for d, hours in needed.items():
        able = [p.id for p in plan.people if p.skills.get(d) == "qualified"]
        rows.append({"discipline": d, "needed": hours, "free": sum(free[p] for p in able), "people": len(able)})
    total, asked = sum(free.values()), sum(needed.values())
    return {"free": total, "needed": asked, "fits": total >= asked, "disciplines": rows}


def verdict(plan: Plan, before: dict, now: dict) -> dict:
    request = request_of(plan)
    old = {i["id"]: i for i in before["items"]}
    late = missed(now)
    if not request:
        if not late:
            return {"tone": "yes", "headline": "Every promised date holds.", "breaks": []}
        n = len(late)
        return {"tone": "no", "headline": f"{n} promised {'date does' if n == 1 else 'dates do'} not hold.",
                "breaks": [i["id"] for i in late]}
    own = next(i for i in now["items"] if i["id"] == request.id)
    worse = made_later(before, now)
    new = [i for i in worse if not old[i["id"]]["late_days"]]
    fixed = sum(i["fixed"] for i in new)
    own_text = "it ships on time" if own["status"] == "held" else (
        f"it ends after this {HORIZON_WEEKS} week plan, so its own date is not checked") if own["status"] == "beyond" else (
        "it has no ship date" if not own["ship"] else f"it ships {plural(own['late_days'], 'working day')} late")
    stuck = len(missed(before))
    anyway = (f" {stuck} other promised {'date fails' if stuck == 1 else 'dates fail'} with or without it."
              if stuck else "")
    if not worse and own["status"] == "held":
        return {"tone": "yes", "headline": f"Yes. It ships on time and no other date moves.{anyway}", "breaks": []}
    if not worse:
        lead = "Not sure" if own["status"] == "beyond" else "Not by that date"
        return {"tone": "no", "headline": f"{lead}: {own_text}. No other date moves.{anyway}", "breaks": []}
    n, again = len(new), len(worse) - len(new)
    cost = []
    if n:
        cost.append(f"{n} promised {'date breaks' if n == 1 else 'dates break'}")
    if fixed:
        cost[0] += f", {fixed} of them fixed" if n > 1 else ", and it is a fixed one"
    if again:
        cost.append(f"{again} {'date that was late already gets' if again == 1 else 'dates that were late already get'}"
                    " later")
    cost = ", and ".join(cost)
    return {"tone": "no", "headline": f"Not as asked: {own_text}, but {cost}.", "breaks": [i["id"] for i in worse]}


def evaluate(plan: Plan, moves) -> dict:
    before = run(plan, Scenario.of(plan, with_request=False))
    asked = run(plan, Scenario.of(plan))
    trial = run(plan, apply_moves(plan, Scenario.of(plan), moves)) if moves else None
    return {"horizon": {"start": plan.start.isoformat(), "end": workdays(plan)[-1].isoformat(), "weeks": HORIZON_WEEKS},
            "before": before, "asked": asked, "trial": trial,
            "verdict": verdict(plan, before, asked), "sheet": sheet(plan, before, request_of(plan))}


# What to trade

def candidates(plan: Plan, sc: Scenario, now: dict, limit: int) -> tuple[list[dict], list[dict]]:
    """Single moves worth running, and the partner bookings the budget rules out."""
    items = {i.id: i for i in plan.items}
    active = [i for i in sc.order if i not in sc.paused]
    request = request_of(plan)
    late = sorted(missed(now), key=lambda i: (not i["fixed"], -i["late_days"]))
    movable = ([request.id] if request else []) + [i["id"] for i in late if not request or i["id"] != request.id]
    size = len(sc.order)
    spots = sorted({n * (size - 1) // 11 for n in range(12)})
    place = [{"kind": "place", "item": iid, "position": n} for iid in movable for n in spots if n != sc.order.index(iid)]
    pause = [{"kind": "pause", "item": iid} for iid in active if not items[iid].fixed and items[iid].state != "asked"]
    coach, partner, too_dear = [], [], []
    used = [d for d in DISCIPLINES if any(t.discipline == d for i in active for t in items[i].tasks)]
    for d in used:
        able = [p for p in plan.people if p.skills.get(d) == "qualified"][:4]
        for learner in (p for p in plan.people if p.skills.get(d) == "learning"):
            if not any(x[0] == d and x[2] == learner.id for x in sc.pairings):
                coach += [{"kind": "coach", "discipline": d, "mentor": m.id, "learner": learner.id} for m in able]
    spent = now["summary"]["cost"]
    for iid in active:
        for d in dict.fromkeys(t.discipline for t in items[iid].tasks):
            if (iid, d) in sc.partners:
                continue
            fits = spent + partner_cost(plan, items[iid], d) <= plan.partner_budget
            (partner if fits else too_dear).append({"kind": "partner", "item": iid, "discipline": d})
    # One of each kind in turn, so that the limit never drops a whole kind.
    mixed = [m for group in zip_longest(place, pause, coach, partner) for m in group if m]
    return mixed[:limit], too_dear


def partner_cost(plan: Plan, item, discipline: str) -> int:
    return sum(t.hours for t in item.tasks if t.discipline == discipline) * plan.partner_rate


def compatible(a: dict, b: dict) -> bool:
    if "item" in a and a.get("item") == b.get("item") and "pause" in (a["kind"], b["kind"]):
        return False
    return not (a["kind"] == b["kind"] == "place")


def describe(plan: Plan, sc: Scenario, move: dict) -> str:
    """Words for one move, given the order it is applied to."""
    names = {p.id: p.name for p in plan.people}
    titles = {i.id: i.title for i in plan.items}
    if move["kind"] == "place":
        rest = [i for i in sc.order if i != move["item"]]
        n = min(move["position"], len(rest))
        where = f"behind {titles[rest[n - 1]]}" if n else "ahead of everything else"
        return f"Put {titles[move['item']]} {where}"
    if move["kind"] == "pause":
        return f"Pause {titles[move['item']]}"
    if move["kind"] == "coach":
        return (f"{names[move['mentor']]} coaches {names[move['learner']]} to sign-off level in {move['discipline']} "
                f"({plan.coaching_hours} h each)")
    item = next(i for i in plan.items if i.id == move["item"])
    return (f"A partner does the {move['discipline']} work in {item.title} "
            f"(${partner_cost(plan, item, move['discipline']):,})")


def steps(plan: Plan, moves) -> list[str]:
    sc, out = Scenario.of(plan), []
    for m in map(as_dict, moves):
        out.append(describe(plan, sc, m))
        sc = apply_moves(plan, sc, [m])
    return out


def still_misses(result: dict) -> str:
    parts = [f"{i['title']} " + (f"ships {plural(i['late_days'], 'day')} late" if i["ship"] else "has no ship date")
             for i in missed(result)]
    return listed(parts)


def options(plan: Plan) -> dict:
    start = Scenario.of(plan)
    now = run(plan, start)
    if not missed(now):
        return {"options": [], "rejected": [], "tried": 0}
    runs = [0]

    def score(moves):
        runs[0] += 1
        sc = apply_moves(plan, start, moves)
        s = schedule(plan, sc)
        return rank(s.summary([s.item_row(i) for i in sc.order]), moves)

    limit = SEARCH_TASKS // sum(len(i.tasks) for i in plan.items)
    singles, too_dear = candidates(plan, start, now, limit)
    limit -= len(singles)
    scored = sorted(((score([m]), n) for n, m in enumerate(singles)))
    by_move = {n: s for s, n in scored}
    tried = [(s, [singles[n]]) for s, n in scored]
    order = [n for _, n in scored]
    # Two moves only when no single one keeps every date. The most promising pairs run first.
    if scored and any(scored[0][0][:3]):
        pairs = sorted(combinations(range(len(order)), 2), key=lambda ab: (ab[0] + ab[1], ab))
        for a, b in pairs:
            if limit <= 0:
                break
            one, two = singles[order[a]], singles[order[b]]
            if not compatible(one, two):
                continue
            both = sorted((one, two), key=lambda m: m["kind"] == "place")
            if sum(partner_cost(plan, next(i for i in plan.items if i.id == m["item"]), m["discipline"])
                   for m in both if m["kind"] == "partner") + now["summary"]["cost"] > plan.partner_budget:
                continue
            limit -= 1
            s = score(both)
            if s[:3] < min(by_move[order[a]], by_move[order[b]])[:3]:
                tried.append((s, both))
    tried.sort(key=lambda t: (t[0], str(t[1])))
    base = promises(now["summary"])

    shown, kinds = [], set()
    for s, moves in tried:
        kind = tuple(sorted(m["kind"] for m in moves))
        if s[:3] < base and kind not in kinds and len(shown) < 4:
            kinds.add(kind)
            result = run(plan, apply_moves(plan, start, moves))
            shown.append({"moves": moves, "steps": steps(plan, moves), "summary": result["summary"],
                          "extra_cost": result["summary"]["cost"] - now["summary"]["cost"],
                          "extra_coaching": result["summary"]["coaching_hours"] - now["summary"]["coaching_hours"],
                          "rescues": rescues(now, result), "left": still_misses(result) if missed(result) else ""})
    return {"options": shown, "rejected": rejected(plan, start, base, tried, too_dear, kinds, now), "tried": runs[0]}


def rescues(now: dict, then: dict) -> list[dict]:
    """For each date the trade saves, the task that gets through sooner and who does it."""
    after = {i["id"]: i for i in then["items"]}
    out = []
    for old in missed(now):
        new = after[old["id"]]
        if new["status"] not in ("held", "beyond"):
            continue
        gains = [(date.fromisoformat(a["approved"]) - date.fromisoformat(b["approved"]), -n)
                 for n, (a, b) in enumerate(zip(old["tasks"], new["tasks"], strict=True))
                 if a["approved"] and b["approved"]]
        because = "It can be approved now."
        if gains and max(gains)[0].days > 0:
            n = -max(gains)[1]
            a, b = old["tasks"][n], new["tasks"][n]
            because = (f"{b['title']} is approved {day_text(date.fromisoformat(b['approved']))} "
                       f"instead of {day_text(date.fromisoformat(a['approved']))}.")
        out.append({"id": old["id"], "title": old["title"], "from": old["ship"], "to": new["ship"], "because": because})
    return out


def rejected(plan, start, base, tried, too_dear, kinds, now) -> list[dict]:
    """The obvious answers that do not work here, each with what goes wrong."""
    out = []
    for kind in ("partner", "coach", "pause", "place"):
        if (kind,) in kinds:
            continue
        best = next(((s, m) for s, m in tried if len(m) == 1 and m[0]["kind"] == kind), None)
        if best:
            result = run(plan, apply_moves(plan, start, best[1]))
            if not missed(result):
                continue
            text = still_misses(result)
            lead = "No better than now" if best[0][:3] >= base else "Helps, but not enough"
            out.append({"moves": best[1], "steps": steps(plan, best[1]), "reason": f"{lead}: {text}."})
        elif kind == "partner" and too_dear:
            items = {i.id: i for i in plan.items}
            late = {i["id"] for i in missed(now)}
            m = min(too_dear, key=lambda x: (x["item"] not in late, partner_cost(plan, items[x["item"]],
                                                                               x["discipline"])))
            cost = partner_cost(plan, items[m["item"]], m["discipline"]) + now["summary"]["cost"]
            out.append({"moves": [m], "steps": steps(plan, [m]),
                        "reason": f"Costs ${cost:,} in total, over the ${plan.partner_budget:,} partner budget."})
    return out


# Who the plan leans on

def coverage(plan: Plan) -> dict:
    base = Scenario.of(plan, with_request=False)
    normal = {i["id"]: i["late_days"] for i in run(plan, base)["items"]}
    days = range(sum(d.toordinal() < plan.start.toordinal() + 14 for d in workdays(plan)))
    people = []
    for p in plan.people:
        without = run(plan, base.but(absent=frozenset((p.id, d) for d in days)))
        worse = [i for i in missed(without) if i["late_days"] > normal[i["id"]]]
        people.append({"id": p.id, "breaks": [i["id"] for i in worse], "fixed": sum(i["fixed"] for i in worse)})
    return {"people": people,
            "disciplines": [{"discipline": d,
                             "qualified": sum(p.skills.get(d) == "qualified" for p in plan.people),
                             "learning": sum(p.skills.get(d) == "learning" for p in plan.people)}
                            for d in DISCIPLINES]}
