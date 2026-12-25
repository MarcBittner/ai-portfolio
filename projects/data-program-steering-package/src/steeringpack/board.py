"""Turns outcomes into what the page shows: the package, what each other answer would do, and the note for the meeting."""
import math
import threading
from collections import OrderedDict

from .model import Program
from .package import Outcome, Planner, best, lapsed, last_notice_day, way_out
from .schedule import date_of, due_number

_plans: OrderedDict[str, list[Outcome]] = OrderedDict()
_lock = threading.Lock()


def plans(program: Program) -> list[Outcome]:
    """The packages of the last few programs, so that a click does not work them out again."""
    key = program.model_dump_json()
    with _lock:
        if key in _plans:
            _plans.move_to_end(key)
            return _plans[key]
    outcomes = Planner(program).all()  # outside the lock, so that a large program holds nobody else up
    with _lock:
        _plans[key] = outcomes
        while len(_plans) > 8:
            _plans.popitem(last=False)
    return outcomes


def dollars(x: float) -> str:
    return f"${round(x):,}" if x >= 0 else f"-${round(-x):,}"


def percent(x: float) -> float:
    """Rounded down, so a margin just below the floor never looks as if it were on it."""
    return math.floor(x * 10 + 1e-9) / 10


def day(d) -> str:
    return f"{d:%a} {d.day} {d:%b}"


def upper(s: str) -> str:
    return s[0].upper() + s[1:]


def todo(p: Program, o: Outcome) -> list[str]:
    """The written notices this package needs. They are often due before the committee meets."""
    out = []
    for e, event in p.events.items():
        last = last_notice_day(p, event)
        if last and event.options[o.picks[e]].charge != "nothing" and not lapsed(p, event, "claim"):
            before = ", before the meeting" if last < p.contract.meeting else ""
            out.append(f"Send the written notice about \"{event.name}\" by {day(last)}{before}.")
    return out


def broken_text(p: Program, o: Outcome) -> list[str]:
    out = []
    for b in o.broken:
        if b == "margin":
            out.append(f"The margin is {percent(o.margin):.1f}%, below the floor of {p.contract.margin_floor:g}%.")
        elif b == "reserve":
            out.append(f"The client is asked for {dollars(o.ask)} and can sign for {dollars(p.contract.client_reserve)}.")
        elif b == "claim":
            for e, event in p.events.items():
                if lapsed(p, event, event.options[o.picks[e]].charge):
                    out.append(f"The written notice for the claim was due by {day(last_notice_day(p, event))}. The claim is gone.")
        else:
            n = o.late[b]
            out.append(f"{upper(p.milestones[b].name)} is {n} working day{'s' * (n > 1)} late.")
    return out


def summary(p: Program, o: Outcome) -> dict:
    return {
        "picks": o.picks, "margin": percent(o.margin), "profit": round(o.profit), "ask": round(o.ask),
        "asks": {e: round(v) for e, v in o.asks.items()}, "overage": round(o.overage), "cost_to_go": round(o.cost_to_go),
        "milestones": {m: {"date": date_of(p.today, max(0, d)).isoformat(), "late": o.late[m],
                           "spare": max(0, due_number(p.today, p.milestones[m].due) - d)} for m, d in o.milestones.items()},
        "broken": o.broken, "why": broken_text(p, o),
    }


def bars(p: Program, o: Outcome) -> list[dict]:
    base = p.items
    out = [{"id": i, "name": w.name, "layer": w.layer, "role": p.roles[w.role].name, "effort": w.effort,
            "start": o.schedule.start[i], "end": o.schedule.end[i], "new": i not in base}
           for i, w in o.work.items()]
    layers = ["platform", "bronze", "silver", "gold", "reports"]
    return sorted(out, key=lambda b: (layers.index(b["layer"]), b["start"], b["end"]))


def note(p: Program, o: Outcome) -> str:
    c = p.contract
    lines = [f"Steering committee, {day(c.meeting)}", p.name, ""]
    ask, tell = [], []
    for e, event in p.events.items():
        option = event.options[o.picks[e]]
        amount = o.asks.get(e, 0)
        text = f"{event.name}. Our answer: {option.name[0].lower()}{option.name[1:]}."
        if option.gives_up:
            text += f" {option.gives_up}"
        if amount:
            text += f" Price: {dollars(amount)}."
        (ask if amount or option.starts != "now" or option.gives_up else tell).append(text)
    if ask:
        lines += ["To decide:"] + [f"{n}. {t}" for n, t in enumerate(ask, 1)] + [""]
    if tell:
        lines += ["To know:"] + [f"- {t}" for t in tell] + [""]
    lines.append("Dates with these answers:")
    for m, x in p.milestones.items():
        when = date_of(p.today, max(0, o.milestones[m]))
        lines.append(f"- {upper(x.name)}: {day(when)}, agreed {day(x.due)}" + (f", {o.late[m]} working day{'s' * (o.late[m] > 1)} late" if o.late[m] else ""))
    lines += ["", f"Asked of the client: {dollars(o.ask)} of the {dollars(c.client_reserve)} it can sign for."]
    return "\n".join(lines + todo(p, o))


def board(p: Program, picks: dict[str, str] | None, prefer: str) -> dict:
    outcomes = plans(p)
    by_picks = {tuple(o.picks.values()): o for o in outcomes}

    def find(choice: dict[str, str]) -> Outcome:
        return by_picks[tuple(choice[e] for e in p.events)]

    first = find({e: next(iter(x.options)) for e, x in p.events.items()})
    top = best(p, outcomes, prefer)
    mine = find(picks) if picks else first
    events = []
    for e, event in p.events.items():
        options = []
        for i, option in event.options.items():
            o = find({**mine.picks, e: i})
            options.append({"id": i, "name": option.name, "price": round(o.asks.get(e, 0)), "charge": option.charge,
                            "gives_up": option.gives_up, "lost": lapsed(p, event, option.charge), **{k: v for k, v in summary(p, o).items() if k != "picks"}})
        last = last_notice_day(p, event)
        events.append({"id": e, "name": event.name, "detail": event.detail, "cause": event.cause, "options": options,
                       "notice": last.isoformat() if last and any(o.charge != "nothing" for o in event.options.values()) else None,
                       "lapsed": lapsed(p, event, "claim")})
    good = [o for o in outcomes if not o.broken]
    return {
        "name": p.name, "today": p.today.isoformat(), "meeting": p.contract.meeting.isoformat(),
        "limits": {"margin_floor": p.contract.margin_floor, "client_reserve": p.contract.client_reserve,
                   "milestones": {m: {"name": x.name, "due": x.due.isoformat()} for m, x in p.milestones.items()}},
        "tried": len(outcomes), "good": len(good),
        "first": summary(p, first), "mine": summary(p, mine), "suggested": summary(p, top),
        "events": events, "way_out": [] if good else way_out(p, outcomes),
        "bars": bars(p, mine), "due": {m: due_number(p.today, x.due) for m, x in p.milestones.items()},
        "note": note(p, mine), "todo": todo(p, mine),
    }
