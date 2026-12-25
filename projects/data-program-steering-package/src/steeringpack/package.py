"""A package is one answer for each event. This works out what a package does to dates, margin and the client's bill."""
import math
from dataclasses import dataclass, field
from datetime import timedelta
from itertools import product
from math import prod

from .model import Event, Program
from .schedule import HORIZON, NEVER, TRIES, Schedule, Unplannable, Work, date_of, day_number, due_number, plan

ABSENT = "absent"  # as if the event had not happened
Picks = dict[str, str | None]  # event -> option, None while nobody has decided


@dataclass
class Outcome:
    picks: Picks
    schedule: Schedule
    work: dict[str, Work]
    end: int = 0
    milestones: dict[str, int] = field(default_factory=dict)
    late: dict[str, int] = field(default_factory=dict)
    staffed: dict[str, int] = field(default_factory=dict)
    cost_to_go: float = 0
    overage: float = 0
    asks: dict[str, float] = field(default_factory=dict)
    margin: float = 0
    profit: float = 0
    broken: list[str] = field(default_factory=list)

    @property
    def ask(self) -> float:
        return sum(self.asks.values())


def last_notice_day(program: Program, event: Event):
    if event.cause != "client" or event.happened is None:
        return None
    day = event.happened - timedelta(days=max(0, event.happened.weekday() - 4))  # A weekend adds no days.
    return date_of(day, program.contract.notice_days)


def lapsed(program: Program, event: Event, charge: str) -> bool:
    last = last_notice_day(program, event)
    return charge != "nothing" and last is not None and program.today > last


def refuse(program: Program, event: Event, charge: str) -> str | None:
    if charge == "nothing":
        return None
    if lapsed(program, event, charge):
        return f"The written notice was due by {last_notice_day(program, event):%a %-d %b}. The claim is gone."
    return None


class Planner:
    """Keeps schedules, because many packages differ in who pays and not in the work."""

    def __init__(self, program: Program):
        self.program = program
        self.schedules: dict[tuple, tuple] = {}
        # A large program with many packages gets fewer tries for each, so that the answer still comes in seconds.
        size = len(program.items) * prod(len(e.options) for e in program.events.values())
        self.tries = max(10, min(TRIES, TRIES * 1700 // size))
        meeting = max(0, day_number(program.today, program.contract.meeting))
        self.offset = {"now": 0, "meeting": meeting + 1, "signed": meeting + 1 + program.contract.signing_days}

    def _work(self, picks: Picks) -> tuple[dict[str, Work], dict[str, set[str]]]:
        p = self.program
        work = {i: Work(x.name, x.layer, x.role, x.effort, x.people, set(x.after), x.earliest) for i, x in p.items.items()}
        needs = {m: set(x.needs) for m, x in p.milestones.items()}
        dropped = set()
        effects = []
        for e, event in p.events.items():
            if picks[e] == ABSENT:
                continue
            effects.append((event, 0))
            if picks[e] is None:
                continue
            option = event.options[picks[e]]
            effects.append((option, self.offset[option.starts]))
        for effect, offset in effects:
            for i, x in effect.add.items():
                work[i] = Work(x.name, x.layer, x.role, x.effort, x.people, set(x.after), max(x.earliest, offset))
        for effect, offset in effects:
            dropped |= set(effect.drop)
            for i, n in effect.extra.items():
                if i in work:
                    work[i].effort += n
            for i, a in effect.after.items():
                if i in work:
                    work[i].after |= set(a)
            for m, a in effect.milestone.items():
                needs[m] |= set(a)
        # The event delays a start. An answer may bring it forward again, but not make it later.
        starts: dict[str, int] = {}
        for effect, _ in effects:
            for i, n in effect.earliest.items():
                starts[i] = min(n, starts.get(i, NEVER))
        for i, n in starts.items():
            if i in work:
                work[i].earliest = max(work[i].earliest, n)
        for e, event in p.events.items():
            if picks[e] == ABSENT:
                continue
            for i in event.holds:
                if picks[e] is None:
                    work[i].held = True
                else:
                    work[i].earliest = max(work[i].earliest, self.offset[event.options[picks[e]].starts])
        for i in dropped:
            work.pop(i, None)
        for w in work.values():
            w.after = {a for a in w.after if a in work}
        return work, {m: {i for i in a if i in work} for m, a in needs.items()}

    def schedule(self, picks: Picks, days: int | None = None) -> tuple[dict[str, Work], dict[str, set[str]], Schedule]:
        work, needs = self._work(picks)
        key = (days, tuple((i, w.effort, w.earliest, w.held, w.people, tuple(sorted(w.after))) for i, w in work.items()),
               tuple((m, tuple(sorted(a))) for m, a in needs.items()))
        if key not in self.schedules:
            self.schedules[key] = plan(self.program, work, needs, days or HORIZON, self.tries)
        return work, needs, self.schedules[key]

    def staffed(self, work: dict[str, Work], done: Schedule) -> tuple[int, dict[str, int]]:
        """Working days until the program ends, and the person-days each role is on it, waiting included."""
        for i, w in work.items():
            if i not in done.end:
                raise Unplannable(f'"{w.name}" is not finished within {NEVER} working days. Check people and start days.')
        end = max(done.end.values(), default=-1) + 1
        out = {}
        for r, role in self.program.roles.items():
            last = max((done.end[i] + 1 for i, w in work.items() if w.role == r), default=0)
            out[r] = role.people * (end if role.whole_program else last)
        return end, out

    def outcome(self, picks: Picks) -> Outcome:
        p, c = self.program, self.program.contract
        work, needs, done = self.schedule(picks)
        out = Outcome(dict(picks), done, work)
        out.end, out.staffed = self.staffed(work, done)
        out.cost_to_go = sum(n * p.roles[r].cost for r, n in out.staffed.items())
        for m, x in p.milestones.items():
            out.milestones[m] = max((done.end[i] for i in needs[m]), default=-1)
            out.late[m] = max(0, out.milestones[m] - due_number(p.today, x.due))
        for e, event in p.events.items():
            if picks[e] in (None, ABSENT):
                continue
            option = event.options[picks[e]]
            stop = done.end.get(option.stops_overage, out.end - 1) + 1 if option.stops_overage else out.end
            out.overage += event.weekly_overage / 5 * stop
            if option.charge != "nothing" and not refuse(p, event, option.charge):
                out.asks[e] = self.price(e, picks, out)
        revenue = c.fee + out.ask
        out.profit = revenue - c.spent - out.cost_to_go - out.overage
        out.margin = 100 * out.profit / revenue
        self.judge(out)
        return out

    def price(self, e: str, picks: Picks, out: Outcome) -> float:
        """Added work: its person-days. Standing time: the person-days the team is on the program longer because of the event."""
        roles = self.program.roles
        event = self.program.events[e]
        option = event.options[picks[e]]
        if option.charge == "added work":
            total = 0.0
            for effect in (event, option):
                total += sum(x.effort * roles[x.role].bill for x in effect.add.values())
                total += sum(n * roles[out.work[i].role].bill for i, n in effect.extra.items() if i in out.work)
            return total
        work, _, done = self.schedule({**picks, e: ABSENT})
        _, without = self.staffed(work, done)
        return sum(max(0, n - without[r]) * roles[r].bill for r, n in out.staffed.items())

    def judge(self, out: Outcome) -> None:
        p, c = self.program, self.program.contract
        out.broken = [m for m in p.milestones if out.late[m]]
        if out.margin < c.margin_floor:
            out.broken.append("margin")
        if out.ask > c.client_reserve:
            out.broken.append("reserve")
        for e, event in p.events.items():
            if picks_option(event, out.picks[e]) and refuse(p, event, event.options[out.picks[e]].charge):
                out.broken.append("claim")
                break

    def all(self) -> list[Outcome]:
        ids = list(self.program.events)
        return [self.outcome(dict(zip(ids, combination, strict=True)))
                for combination in product(*(self.program.events[e].options for e in ids))]


def picks_option(event: Event, pick: str | None) -> bool:
    return pick in event.options


def given_up(program: Program, picks: Picks) -> int:
    return sum(bool(program.events[e].options[o].gives_up) for e, o in picks.items())


def best(program: Program, outcomes: list[Outcome], prefer: str) -> Outcome:
    """Fewest broken limits, then least late, then nothing the client has to give up, then the reader's preference, then less work."""
    def key(o: Outcome):
        value = (-round(o.profit, 2), o.ask) if prefer == "margin" else (round(o.ask, 2), -o.profit)
        return ("claim" in o.broken, len(o.broken), sum(o.late.values()), given_up(program, o.picks), *value,
                sum(w.effort for w in o.work.values()),
                tuple(list(program.events[e].options).index(i) for e, i in o.picks.items()))

    return min(outcomes, key=key)


def way_out(program: Program, outcomes: list[Outcome]) -> list[dict]:
    """When no package keeps every limit: the smallest single change that would let one through."""
    c = program.contract
    out = []
    for m, x in program.milestones.items():
        late = [o.late[m] for o in outcomes if o.broken == [m]]
        if late:
            day = date_of(program.today, due_number(program.today, x.due) + min(late))
            out.append({"kind": "date", "id": m, "value": day.isoformat(), "text": f"Move {x.name} to {day:%a %-d %b}"})
    margins = [o.margin for o in outcomes if o.broken == ["margin"]]
    if margins and max(margins) >= 0:  # A loss is no floor that anybody can offer.
        floor = math.floor(max(margins) * 10) / 10
        out.append({"kind": "margin", "value": floor, "text": f"Accept a margin of {floor:.1f}%"})
    asks = [o.ask for o in outcomes if o.broken == ["reserve"]]
    if asks:
        need = -(-min(asks) // 1000) * 1000
        out.append({"kind": "reserve", "value": need,
                    "text": f"Get the client to raise the reserve from ${c.client_reserve:,.0f} to ${need:,.0f}"})
    return out


def pass_week(program: Program) -> Program:
    """Five working days in which nobody answers: the team goes on with what is not waiting, and the clock runs."""
    planner = Planner(program)
    undecided = {e: None for e in program.events}
    work, _, done = planner.schedule(undecided, 5)
    p = program.model_copy(deep=True)
    for i, item in p.items.items():
        left = done.left.get(i, item.effort)
        # What an event added to the item is worked on last, and stays with the event.
        for event in p.events.values():
            if i in event.extra:
                event.extra[i] = min(event.extra[i], left)
                left -= event.extra[i]
        item.effort = left
        item.earliest = max(0, item.earliest - 5)
        if i in done.end:
            item.after = []
    busy = {w.role for i, w in work.items() if i not in done.end or done.end[i] >= 0}
    staff = sum(r.people * r.cost * 5 for i, r in p.roles.items() if i in busy or r.whole_program)
    p.contract.spent += staff + sum(e.weekly_overage for e in p.events.values())
    p.today += timedelta(days=7)
    p.contract.meeting += timedelta(days=7)
    for event in p.events.values():
        for i, item in event.add.items():
            item.effort = done.left.get(i, item.effort)
        event.earliest = {i: max(0, n - 5) for i, n in event.earliest.items()}
        for effect in (event, *event.options.values()):
            for item in effect.add.values():
                item.earliest = max(0, item.earliest - 5)
    return p
