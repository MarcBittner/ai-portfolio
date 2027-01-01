"""Which promise breaks, what holds it back, which change saves it, what that change costs the others, and until when."""
from datetime import date

import numpy as np
from pydantic import ValidationError

from . import engine, words
from .model import HORIZON, Plan, due_index, to_date, to_index

LOOK_AHEAD = 30  # working days searched for the last day to decide
LEAST_GAIN = 3  # points; smaller differences are within the noise of 800 runs
WORSE = 5  # points another promise that is already in trouble may lose
PAIR_FROM = 7
OFFERED = 12
MOST_TRIED = 40  # keeps the largest plan allowed within a few seconds


class NotPossible(ValueError):
    pass


def apply(plan: Plan, moves: list[dict]) -> Plan:
    for m in moves:
        plan = _apply_one(plan, m)
    return plan


def _apply_one(plan: Plan, m: dict) -> Plan:
    try:
        text = words.move(plan, m)
        raw = plan.model_dump(mode="json")
        _change(plan, raw, m)
        event = m["kind"] in ("slip", "arrived", "away", "grow")
        raw["decisions"] = [*raw["decisions"], {**text, "event": event}][-60:]
        return Plan.model_validate(raw)
    except ValidationError as e:
        raise NotPossible("This change does not fit the plan: " + e.errors()[0]["msg"]) from None
    except (StopIteration, KeyError, AttributeError, TypeError):
        raise NotPossible("This change does not fit the plan any more. Load the page again.") from None


def _change(plan: Plan, raw: dict, m: dict) -> None:
    kind = m["kind"]
    items = {i["id"]: i for i in raw["items"]}
    hands = {h["id"]: h for h in raw["handovers"]}
    if kind == "first":
        mine = closure(plan, m["promise"])
        raw["items"].sort(key=lambda i: i["id"] not in mine)
    elif kind == "owner":
        i = items[m["item"]]
        if i["reviewer"] == m["to"]:
            i["reviewer"] = i["owner"]
        i["owner"] = m["to"]
    elif kind == "reviewer":
        items[m["item"]]["reviewer"] = m["to"]
    elif kind == "support":
        week = next(s for s in raw["support"] if s["monday"] == m["monday"])
        back = words.exchange_week(plan, m)
        if back:
            next(s for s in raw["support"] if s["monday"] == back.monday.isoformat())["person"] = week["person"]
        week["person"] = m["to"]
    elif kind == "workaround":
        waiting = [i for i in raw["items"] if i["handover"] == m["handover"]]
        waiting[0]["days"] += hands[m["handover"]]["workaround"]["days"]
        for i in waiting:
            i["handover"] = None
        raw["handovers"] = [h for h in raw["handovers"] if h["id"] != m["handover"]]
    elif kind == "cut":
        i = items[m["item"]]
        i["days"] = max(0.01, round(i["days"] - i["cut"]["days"], 2))
        i["cut"] = None
    elif kind == "date":
        next(p for p in raw["promises"] if p["id"] == m["promise"])["due"] = m["due"]
    elif kind == "slip":
        h = plan.handover(m["handover"])
        hands[h.id]["due"] = to_date(plan.today, to_index(plan.today, h.due) + m["days"]).isoformat()
    elif kind == "arrived":
        hands[m["handover"]]["arrived"] = True
    elif kind == "away":
        end = to_date(plan.today, m["days"] - 1)
        person = next(p for p in raw["people"] if p["name"] == m["person"])
        person["away"].append({"start": raw["today"], "end": end.isoformat(), "why": "out"})
    elif kind == "grow":
        items[m["item"]]["days"] += m["days"]
    else:
        raise KeyError(kind)


def closure(plan: Plan, promise_id: str) -> set[str]:
    """The items of a promise and everything they wait for."""
    todo = [i.id for i in plan.items if i.promise == promise_id]
    if not todo:
        raise KeyError(promise_id)
    seen: set[str] = set()
    while todo:
        k = todo.pop()
        if k not in seen:
            seen.add(k)
            todo += plan.item(k).after
    return seen


def candidates(plan: Plan, promise_id: str) -> list[dict]:
    mine = closure(plan, promise_id)
    busy = {plan.item(k).owner for k in mine}
    out: list[dict] = [{"kind": "first", "promise": promise_id}]
    for i in plan.items:
        for p in plan.people:
            knows = i.area in p.knows
            if p.name != i.owner and (i.id in mine or (knows and i.owner in busy)):
                out.append({"kind": "owner", "item": i.id, "to": p.name})
            if p.name not in (i.owner, i.reviewer) and knows and i.id in mine:
                out.append({"kind": "reviewer", "item": i.id, "to": p.name})
        if i.cut and (i.id in mine or i.owner in busy):
            out.append({"kind": "cut", "item": i.id})
    waiting = {plan.item(k).handover for k in mine}
    out += [{"kind": "workaround", "handover": h.id} for h in plan.handovers
            if h.id in waiting and h.workaround and not h.arrived]
    due = plan.promise(promise_id).due
    for s in sorted(plan.support, key=lambda s: s.monday):
        if s.person in busy and s.monday <= due and s.monday >= plan.today:
            out += [{"kind": "support", "monday": s.monday.isoformat(), "to": p.name}
                    for p in plan.people if p.name != s.person]
    # On a large plan the changes to this promise's own work come first, those to other work after them.
    own = [m for m in out if m.get("item") is None or m["item"] in mine]
    return (own + [m for m in out if m not in own])[:MOST_TRIED]


def price(plan: Plan, m: dict) -> int:
    """What a change costs, lowest first: the order of work, then who does it, then extra work, then less for the user."""
    if m["kind"] == "owner":
        return 0 if plan.item(m["item"]).area in plan.person(m["to"]).knows else 1
    return {"first": 0, "reviewer": 0, "support": 1, "workaround": 2, "cut": 3, "date": 4}[m["kind"]]


PRICE_WORDS = ("No extra work", "Someone's plan changes", "Extra work for the squad", "Less is delivered",
               "The date moves")


def _option(plan: Plan, draws, before: dict, safe_before: int, promise_id: str, moves: list[dict]) -> dict:
    new, steps = plan, []
    for m in moves:
        steps.append(words.move(new, m))
        new = _apply_one(new, m)
    result = engine.simulate(new, draws)
    after = {k: round(v) for k, v in engine.chances(new, result).items()}
    safe = engine.safe_day(result.promise_finish(promise_id), plan.hold_at)
    names = {p.id: p.name for p in plan.promises}
    worse = [k for k in after if k != promise_id and (
        after[k] < plan.hold_at <= before[k] or (before[k] < plan.hold_at and after[k] < before[k] - WORSE))]
    holds = after[promise_id] >= plan.hold_at
    cost = max(price(plan, m) for m in moves)
    return {"moves": moves, "steps_en": [s["en"] for s in steps], "steps_fr": [s["fr"] for s in steps],
            "en": ", and ".join(s["en"] for s in steps), "chances": after, "gain": after[promise_id] - before[promise_id],
            "days_earlier": safe_before - safe, "safe_date": _date(plan, safe), "breaks": [names[k] for k in worse],
            "verdict": "breaks" if worse else "holds" if holds else "helps", "price": cost,
            "price_words": PRICE_WORDS[cost]}


def _best(options: list[dict], promise_id: str) -> dict | None:
    good = [o for o in options if o["verdict"] == "holds"]
    return min(good, key=lambda o: (o["price"], -o["chances"][promise_id])) if good else None


def _target(m: dict) -> tuple:
    return tuple(m.get(k) for k in ("item", "monday", "handover", "promise"))


def _joined(plan, draws, before, safe_before, promise_id, options) -> dict | None:
    helpers = sorted((o for o in options if o["verdict"] == "helps"), key=lambda o: (-o["gain"], -o["days_earlier"]))[:PAIR_FROM]
    pairs = []
    for n, a in enumerate(helpers):
        for b in helpers[n + 1:]:
            one, two = a["moves"][0], b["moves"][0]
            # Two changes to one item, or two support weeks, can undo each other.
            if _target(one) == _target(two) or one["kind"] == two["kind"] == "support":
                continue
            try:
                pairs.append(_option(plan, draws, before, safe_before, promise_id, [one, two]))
            except NotPossible:
                continue
    return _best(pairs, promise_id)


def chance_if_decided_on(plan: Plan, new: Plan, draws, promise_id: str, days: list[int]) -> list[float]:
    out, state, at = [], engine.start(plan, draws), 0
    for day in sorted(days):
        state = engine.simulate(plan, draws, state=state, first=at, stop=day).state
        at = day
        result = engine.simulate(new, draws, state=engine.carry_over(plan, new, draws, state), first=day)
        out.append(engine.chance(new, result, promise_id))
    return out


def decide_by(plan: Plan, moves: list[dict], draws, promise_id: str) -> int | None:
    """The last working day on which the change still makes the promise hold, when nothing is done before it."""
    def holds(day):
        return round(chance_if_decided_on(plan, new, draws, promise_id, [day])[0]) >= plan.hold_at
    new = apply(plan, moves)
    low, high = 0, min(LOOK_AHEAD, due_index(plan.today, new.promise(promise_id).due))
    # Nobody is taken off support in the middle of the week.
    high = min([high] + [to_index(plan.today, date.fromisoformat(m["monday"])) for m in moves if m["kind"] == "support"])
    if high < 0 or not holds(0):
        return None
    if holds(high):
        return high
    while high - low > 1:
        mid = (low + high) // 2
        low, high = (mid, high) if holds(mid) else (low, mid)
    return low


def needed_by(plan: Plan, draws, promise_id: str, handover_id: str) -> int | None:
    """The last day this handover may arrive with the promise still holding, everything else left to chance."""
    def holds(day):
        fixed = engine.with_luck(draws, arrival={handover_id: np.full(draws.runs, day)})
        return round(engine.chance(plan, engine.simulate(plan, fixed), promise_id)) >= plan.hold_at
    low, high = 0, max(1, due_index(plan.today, plan.promise(promise_id).due))
    if not holds(0):
        return None
    while high - low > 1:
        mid = (low + high) // 2
        low, high = (mid, high) if holds(mid) else (low, mid)
    return low


def causes(plan: Plan, draws, promise_id: str, now: int) -> list[dict]:
    """Take one burden away at a time and look at the chance again."""
    mine = closure(plan, promise_id)
    found = []

    def add(kind, other, luck, ref=None):
        c = round(engine.chance(other, engine.simulate(other, luck), promise_id))
        found.append({"kind": kind, "chance": c, "gain": c - now, **words.cause(plan, kind, ref)})

    waiting = {plan.item(k).handover for k in mine}
    for h in plan.handovers:
        if h.id in waiting and not h.arrived:
            day = max(0, to_index(plan.today, h.due))
            add("handover", plan, engine.with_luck(draws, arrival={h.id: np.full(draws.runs, day)}), h.id)
    add("order", _apply_one(plan, {"kind": "first", "promise": promise_id}), draws)
    if plan.support:
        add("support", plan.model_copy(update={"support": []}), draws)
    if any(p.away for p in plan.people):
        add("away", plan.model_copy(update={"people": [p.model_copy(update={"away": []}) for p in plan.people]}), draws)
    if any(engine.pace(plan, x, plan.item(k).area) > 1 for k in mine for x in (plan.item(k).owner, plan.item(k).reviewer)):
        add("learning", plan.model_copy(update={"learning_factor": 1.0}), draws)
    add("size", plan, engine.with_luck(draws, ratio={k: np.ones(draws.runs) for k in mine}))
    return sorted(found, key=lambda c: -c["gain"])


def _handovers(plan: Plan, draws, promise_id: str) -> list[dict]:
    waiting = {plan.item(k).handover for k in closure(plan, promise_id)}
    out = []
    for h in plan.handovers:
        if h.id not in waiting or h.arrived:
            continue
        late, source = engine.lateness(plan, h.team)
        last = needed_by(plan, draws, promise_id, h.id)
        out.append({"id": h.id, "what": h.what, "team": h.team, "due": h.due.isoformat(),
                    "needed_by": to_date(plan.today, last).isoformat() if last is not None else None,
                    "spare_days": last - to_index(plan.today, h.due) if last is not None else None,
                    "in_time": round(float((draws.arrival[h.id] <= last).mean() * 100)) if last is not None else 0,
                    "record": sorted(late), "record_source": source})
    return out


def _busy_with(plan: Plan, typical, promise_id: str, person: str, monday: date) -> str | None:
    """The first item of the promise that this person builds or reviews in that week of the usual run."""
    first = to_index(plan.today, monday)
    log = engine.simulate(plan, typical, keep_log=True).log
    for i in plan.items:
        if i.id in closure(plan, promise_id):
            for kind, who in (("build", i.owner), ("review", i.reviewer)):
                if who == person and any(first <= d < first + 5 for d, _ in log.get((kind, i.id), [])):
                    return i.title
    return None


def why(plan: Plan, typical, promise_id: str, m: dict) -> str | None:
    """Why the recommended change helps, read from the plan itself."""
    kind = m["kind"]
    if kind == "support":
        was = next(s.person for s in plan.support if s.monday.isoformat() == m["monday"])
        weeks = [(was, date.fromisoformat(m["monday"]))]
        back = words.exchange_week(plan, m)
        if back:
            weeks.append((m["to"], back.monday))
        new = _apply_one(plan, m)
        parts = [f'in the week of {words.day(d, "en")} {who} is free for "{title}"' for who, d in weeks
                 if (title := _busy_with(new, typical, promise_id, who, d))]
        return "Then " + ", and ".join(parts) + "." if parts else None
    if kind in ("owner", "reviewer"):
        i = plan.item(m["item"])
        was = i.owner if kind == "owner" else i.reviewer
        need = {p["name"]: p["need"] for p in _people(plan, typical)}
        return f"{was} has {need[was]:g} days of work on the list, {m['to']} has {need[m['to']]:g}."
    if kind == "workaround":
        h = plan.handover(m["handover"])
        usual = to_date(plan.today, int(typical.arrival[h.id][0]))
        return f"By its record, {h.team} usually delivers this by {words.day(usual, 'en')}. The workaround can start now."
    if kind == "cut":
        i = plan.item(m["item"])
        return f"{i.owner} gets {words.amount(i.cut.days, 'en')} back for the next item."
    if kind == "first":
        return "Work for other promises sits above it on the same people's lists today."
    return None


def _date(plan: Plan, index: int) -> str | None:
    return to_date(plan.today, index).isoformat() if index < HORIZON else None


def _people(plan: Plan, typical) -> list[dict]:
    out = []
    for p in plan.people:
        mine = [i for i in plan.items if p.name in (i.owner, i.reviewer)]
        last = max((due_index(plan.today, plan.promise(i.promise).due) for i in mine), default=-1)
        need = sum(float(typical.ratio[i.id][0]) * i.days * engine.pace(plan, p.name, i.area)
                   for i in mine if i.owner == p.name)
        need += sum(plan.review_days * engine.pace(plan, p.name, i.area) for i in mine if i.reviewer == p.name)
        has = float(engine.capacity(plan, p.name)[:last + 1].sum()) if last >= 0 else 0.0
        alone = [a for a in p.knows if not any(a in o.knows for o in plan.people if o is not p)
                 and any(i.area == a for i in plan.items)]
        out.append({"name": p.name, "need": round(need, 1), "has": round(has, 1),
                    "until": _date(plan, last) if last >= 0 else None, "knows": p.knows, "only_one_for": alone})
    return out


def _board(plan: Plan, typical) -> dict:
    run = engine.simulate(plan, typical, keep_log=True)
    last = max([due_index(plan.today, p.due) for p in plan.promises]
               + [int(run.item_finish(i.id)[0]) for i in plan.items if run.item_finish(i.id)[0] < HORIZON])
    days = min(HORIZON, last + 2)
    rows = []
    for i in plan.items:
        rows.append({"id": i.id, "title": i.title, "promise": i.promise, "owner": i.owner, "reviewer": i.reviewer,
                     "build": [d for d, _ in run.log.get(("build", i.id), [])],
                     "review": [d for d, _ in run.log.get(("review", i.id), [])],
                     "arrival": int(typical.arrival[i.handover][0]) if i.handover else None,
                     "due": due_index(plan.today, plan.promise(i.promise).due)})
    return {"days": [to_date(plan.today, d).isoformat() for d in range(days)], "rows": rows}


def review(plan: Plan, promise_id: str | None) -> dict:
    draws = engine.draw(plan)
    base = engine.simulate(plan, draws)
    now = {k: round(v) for k, v in engine.chances(plan, base).items()}
    if promise_id not in now:
        promise_id = min(now, key=lambda k: (now[k], plan.promise(k).due))
    promises = []
    for p in plan.promises:
        finish = base.promise_finish(p.id)
        promises.append({"id": p.id, "name": p.name, "to": p.to, "due": p.due.isoformat(), "chance": now[p.id],
                         "holds": now[p.id] >= plan.hold_at, "safe_date": _date(plan, engine.safe_day(finish, plan.hold_at)),
                         "early": _date(plan, engine.safe_day(finish, 10)), "late": _date(plan, engine.safe_day(finish, 90))})
    me = next(p for p in promises if p["id"] == promise_id)
    safe = engine.safe_day(base.promise_finish(promise_id), plan.hold_at)
    options = []
    for m in candidates(plan, promise_id):
        options.append(_option(plan, draws, now, safe, promise_id, [m]))
    tried = len(options)
    options = [o for o in options if o["gain"] >= LEAST_GAIN or (o["gain"] >= 0 and o["days_earlier"] >= 1)]
    best, last = None, None
    if not me["holds"]:
        best = _best(options, promise_id) or _joined(plan, draws, now, safe, promise_id, options)
        if best:
            last = decide_by(plan, best["moves"], draws, promise_id)
        elif me["safe_date"]:
            best = _option(plan, draws, now, safe, promise_id,
                           [{"kind": "date", "promise": promise_id, "due": me["safe_date"]}])
    rank = {"holds": 0, "breaks": 1, "helps": 2}
    options.sort(key=lambda o: (rank[o["verdict"]], o["price"], -o["gain"]))
    typical = engine.typical(plan)
    past, source = engine.ratios(plan)
    out = {
        "promise": promise_id, "chance": me["chance"], "holds": me["holds"], "safe_date": me["safe_date"],
        "promises": promises, "causes": [c for c in causes(plan, draws, promise_id, me["chance"])
                                         if c["gain"] >= LEAST_GAIN or c["kind"] == "handover"],
        "handovers": _handovers(plan, draws, promise_id), "options": options[:OFFERED], "tried": tried,
        "recommended": best, "why": [w for m in (best["moves"] if best else []) if (w := why(plan, typical, promise_id, m))],
        "decide_by": to_date(plan.today, last).isoformat() if last is not None else None,
        "people": _people(plan, typical), "board": _board(plan, typical),
        "basis": {"runs": draws.runs, "finished": len(plan.history), "source": source,
                  "middle": round(float(np.median(past)), 2), "worst": round(max(past), 2)},
    }
    out["note"] = words.note(plan, out)
    return out
