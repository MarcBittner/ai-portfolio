"""Who must be there, who is there, and what an empty seat costs. No optimiser in this file:
the numbers on the screen come from here, so the planner cannot flatter itself."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from .model import InputError, Move, Person, Scenario, minutes

ZONES = {"Los Angeles": ZoneInfo("America/Los_Angeles"), "London": ZoneInfo("Europe/London")}
HALF = timedelta(minutes=30)
FULL_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
DAY_STARTS = 6  # a row runs from 06:00 to 06:00 Pacific, so a night is never cut at midnight
LEAD_IN = timedelta(hours=2)
WIND_DOWN = timedelta(hours=1)

SHAPES = {
    "Los Angeles": {"noon": ("12:00", "21:00"), "late": ("16:00", "01:00"), "later": ("17:00", "02:00")},
    "London": {"early": ("05:00", "14:00"), "late": ("15:00", "00:00")},
}
CALL_ENDS = "02:00"
LATE = {"late", "later", "early", "on_call"}


@dataclass(frozen=True)
class Seat:
    role: str  # desk, second desk, network, lead
    event: int | None  # network seats belong to one event
    people: float


def _paid_evening_hours(start: str, end: str) -> float:
    a, b = minutes(start), minutes(end)
    b += 1440 if b <= a else 0
    return sum(0.5 for m in range(a, b, 30) if not 480 <= m % 1440 < 1080)


def _length(start: str, end: str) -> float:
    return ((minutes(end) - minutes(start)) % 1440) / 60


class Week:
    def __init__(self, s: Scenario):
        self.s = s
        self.people = {p.id: p for p in s.people}
        la = ZONES["Los Angeles"]
        self.rows = [datetime.combine(s.week + timedelta(days=d), time(DAY_STARTS), la).astimezone(UTC)
                     for d in range(8)]
        self.start = self.rows[0]
        self.n = int((self.rows[7] - self.start) / HALF)
        self.away = {(a.person, d) for a in s.absences for d in range(a.day, a.day + a.days)}
        self.windows = [self._window(e) for e in s.events]
        self.seats = [self._seats(t) for t in range(self.n)]

    # clock

    def at(self, day: int, clock: str, city: str) -> datetime:
        d = self.s.week + timedelta(days=day)
        return datetime.combine(d, time(int(clock[:2]), int(clock[3:])), ZONES[city]).astimezone(UTC)

    def span(self, day: int, start: str, end: str, city: str) -> tuple[datetime, datetime]:
        return self.at(day, start, city), self.at(day + (minutes(end) <= minutes(start)), end, city)

    def slot(self, t: datetime) -> int:
        return int((t - self.start) // HALF)

    def local(self, slot: int, city: str = "Los Angeles") -> datetime:
        return (self.start + slot * HALF).astimezone(ZONES[city])

    def row_of(self, slot: int) -> int:
        t = self.start + slot * HALF
        return max(d for d in range(7) if self.rows[d] <= t)

    def _window(self, e) -> tuple[datetime, datetime]:
        doors = self.at(e.day, e.doors, e.city)
        end = self.at(e.day + (minutes(e.end) <= minutes(e.doors)), e.end, e.city)
        return doors - LEAD_IN, end + WIND_DOWN

    # demand

    def _seats(self, t: int) -> list[Seat]:
        a, b = self.start + t * HALF, self.start + (t + 1) * HALF
        s = self.s.settings
        live = [i for i, (x, y) in enumerate(self.windows) if x < b and y > a]
        crowd = sum(self.s.events[i].people for i in live)

        def office(city):
            now = a.astimezone(ZONES[city])
            return now.weekday() < 5 and 8 <= now.hour < 17

        staff = max(s.overnight_staff, office("Los Angeles") * s.office_staff_la
                    + office("London") * s.office_staff_london)
        seats = [Seat("desk", None, staff + crowd)]
        if office("Los Angeles") and s.office_staff_la:
            seats.append(Seat("second desk", None, s.office_staff_la / 2))
        if live:
            seats.append(Seat("lead", None, crowd))
        seats += [Seat("network", i, self.s.events[i].people) for i in live]
        return seats

    # supply

    def shift(self, p: Person, day: int, name: str | None) -> tuple[str, str] | None:
        """Local start and end of a shift on a day; None when the person is off."""
        if (p.id, day) in self.away or name == "rest":
            return None
        if name in SHAPES[p.city]:
            return SHAPES[p.city][name]
        return (p.start, p.end) if day % 7 in p.days else None

    def slots(self, p: Person, day: int, name: str | None) -> range:
        times = self.shift(p, day, name)
        if not times:
            return range(0)
        a, b = self.span(day, *times, p.city)
        return range(self.slot(a), self.slot(b))

    def call_slots(self, p: Person, day: int, name: str | None) -> range:
        if name != "on_call" or (p.id, day) in self.away:
            return range(0)
        return range(self.slot(self.at(day, p.end, p.city)), self.slot(self.at(day + 1, CALL_ENDS, p.city)))

    def options(self, p: Person, day: int) -> list[str]:
        """The changes a person can be asked for on a day."""
        if not p.movable or (p.id, day) in self.away or not 0 <= day <= 6:
            return []
        if day not in p.days:
            return list(SHAPES[p.city])
        call = p.team == "lead" and CALL_ENDS < p.start < p.end
        return [*SHAPES[p.city], "rest", *(["on_call"] if call else [])]

    def price(self, p: Person, day: int, name: str | None) -> float:
        s = self.s.settings
        if not name or name == "rest" or (p.id, day) in self.away:
            return 0.0
        if name == "on_call":
            return s.call_fee
        times = SHAPES[p.city][name]
        if day not in p.days:
            return _length(*times) * p.rate * s.overtime_rate / 100
        return _paid_evening_hours(*times) * p.rate * s.evening_premium / 100

    def names(self, moves: list[Move]) -> dict[tuple[str, int], str]:
        out = {}
        for m in moves:
            if m.person not in self.people:
                raise InputError(f"{m.person} is not in the roster")
            if (m.person, m.day) in out:
                raise InputError(f"{m.person} has two shifts on {FULL_DAYS[m.day]}")
            out[m.person, m.day] = m.shift
        return out

    def on_shift(self, moves: list[Move], until: int | None = None) -> tuple[dict, dict]:
        """slot -> ids of people on shift, and slot -> ids on call from home."""
        names = self.names(moves)
        here, call = defaultdict(set), defaultdict(set)
        until = until or self.n
        for p in self.s.people:
            for day in range(-2, 10):
                name = names.get((p.id, day))
                for t in self.slots(p, day, name):
                    if 0 <= t < until:
                        here[t].add(p.id)
                for t in self.call_slots(p, day, name):
                    if 0 <= t < until:
                        call[t].add(p.id)
        return here, call

    # judgement

    def empty_seats(self, here: dict, call: dict) -> dict[tuple[str, int | None, int], float]:
        """(role, event, slot) -> people who depend on a seat nobody fills."""
        empty = {}
        for t in range(self.n):
            on = [self.people[i] for i in here[t]]
            groups = defaultdict(list)
            for seat in self.seats[t]:
                key = (seat.role, self.s.events[seat.event].city) if seat.event is not None else \
                    ("desk" if "desk" in seat.role else seat.role, None)
                groups[key].append(seat)
            for (role, city), seats in groups.items():
                have = sum(p.team == role and city in (None, p.city) for p in on)
                if role == "lead":
                    have += len(call[t] - here[t])
                for seat in sorted(seats, key=lambda x: -x.people)[have:]:
                    if seat.people:
                        empty[seat.role, seat.event, t] = seat.people
        return empty

    def cold(self, here: dict) -> list[int]:
        """Slots at which the desk changes completely and nobody sees both sides."""
        desk = [{i for i in here[t] if self.people[i].team == "desk"} for t in range(self.n)]
        return [t for t in range(1, self.n) if desk[t - 1] and desk[t] and not desk[t - 1] & desk[t]]

    def runs(self, empty: dict) -> list[dict]:
        """Join neighbouring empty half hours of one seat into the gaps a reader sees."""
        out, open_ = [], {}
        for (role, event, t), people in sorted(empty.items(), key=lambda kv: kv[0][2]):
            row = self.row_of(t)
            g = open_.get((role, event))
            if not g or g["to"] != t or g["day"] != row:
                g = {"role": role, "event": event, "day": row, "from": t, "to": t, "people_hours": 0.0,
                     "live": set()}
                open_[role, event] = g
                out.append(g)
            g["to"] = t + 1
            g["people_hours"] += people / 2
            g["live"] |= {event} if event is not None else {
                x.event for x in self.seats[t] if x.event is not None}
        for g in out:
            live = sorted(g.pop("live"), key=lambda i: -self.s.events[i].people)
            g["events"] = [self.s.events[i].name for i in live]
            g["sites"] = list(dict.fromkeys(self.s.events[i].site for i in live))
            g["city"] = self.s.events[g["event"]].city if g["event"] is not None else None
            g["hours"] = (g["to"] - g["from"]) / 2
            for key, city in (("pt", "Los Angeles"), ("london", "London")):
                g[key + "_from"] = f"{self.local(g['from'], city):%H:%M}"
                g[key + "_to"] = f"{self.local(g['to'], city):%H:%M}"
        return sorted(out, key=lambda g: -g["people_hours"])

    def evaluate(self, moves: list[Move]) -> dict:
        here, call = self.on_shift(moves)
        empty = self.empty_seats(here, call)
        cold = self.cold(here)
        handover = [{"slot": t, "day": self.row_of(t), "pt": f"{self.local(t):%H:%M}",
                     "london": f"{self.local(t, 'London'):%H:%M}", "people_hours": self.seats[t][0].people / 2}
                    for t in cold]
        names = self.names(moves)
        return {
            "at_risk": sum(empty.values()) / 2 + sum(h["people_hours"] for h in handover),
            "gaps": self.runs(empty),
            "cold_handovers": handover,
            "events": [self._event(i, empty) for i in range(len(self.s.events))],
            "cost": sum(self.price(self.people[i], d, n) for (i, d), n in names.items()),
            "lanes": self._lanes(here, call, empty),
        }

    def _event(self, i: int, empty: dict) -> dict:
        e, (a, b) = self.s.events[i], self.windows[i]
        first, last = max(0, self.slot(a)), min(self.n, self.slot(b - timedelta(seconds=1)) + 1)
        missing = {role for role, ev, t in empty
                   if first <= t < last and role != "second desk" and ev in (None, i)}
        start = self.at(e.day + (minutes(e.start) < minutes(e.doors)), e.start, e.city)
        end = b - WIND_DOWN
        rows = {k: (v - self.start) / HALF for k, v in
                (("window_from", a), ("window_to", b), ("doors_slot", a + LEAD_IN), ("end_slot", end))}
        return {**e.model_dump(), **rows, "missing": sorted(missing), "covered": not missing,
                "row": self.row_of(max(0, min(self.n - 1, first))),
                "pt_start": f"{start.astimezone(ZONES['Los Angeles']):%H:%M}"}

    def _lanes(self, here: dict, call: dict, empty: dict) -> list[dict]:
        out = []
        for d in range(7):
            a, b = self.slot(self.rows[d]), self.slot(self.rows[d + 1])
            lanes = {}
            for role in ("desk", "network", "lead"):
                runs = []
                for t in range(a, b):
                    on = [self.people[i] for i in here[t] if self.people[i].team == role]
                    state = {"la": sum(p.city == "Los Angeles" for p in on),
                             "london": sum(p.city == "London" for p in on),
                             "call": len(call[t] - here[t]) if role == "lead" else 0,
                             "empty": sum((role, x, t) in empty for x in (None, *range(len(self.s.events)))),
                             "second": role == "desk" and ("second desk", None, t) in empty}
                    if runs and runs[-1]["state"] == state:
                        runs[-1]["to"] = t + 1 - a
                    else:
                        runs.append({"from": t - a, "to": t + 1 - a, "state": state})
                lanes[role] = [{"from": r["from"], "to": r["to"], **r["state"]} for r in runs]
            out.append({"day": d, "date": f"{self.s.week + timedelta(days=d)}", "first": a, "slots": b - a,
                        "hours": [[f"{self.local(t):%H}", f"{self.local(t, 'London'):%H}"]
                                  for t in range(a, b, 2)],
                        "lanes": lanes})
        return out


def rest_hours(w: Week, p: Person, day: int, first: str | None, second: str | None) -> float | None:
    a, b = w.shift(p, day, first), w.shift(p, day + 1, second)
    if not a or not b:
        return None
    return (w.span(day + 1, *b, p.city)[0] - w.span(day, *a, p.city)[1]).total_seconds() / 3600


def _day_name(day: int) -> str:
    return "the Sunday before" if day < 0 else "the next Monday" if day > 6 else FULL_DAYS[day]


def breaks(w: Week, moves: list[Move], extra_shifts: int = 1) -> list[str]:
    """Working rules that these moves break. A break already in the reader's own roster is not reported."""
    s, names, out = w.s.settings, w.names(moves), []
    for (pid, day), name in names.items():
        p = w.people[pid]
        if (pid, day) not in w.away and name not in w.options(p, day):
            out.append(f"{pid} cannot work the shift {name.replace('_', ' ')} on {FULL_DAYS[day]}.")
    for p in w.s.people:
        mine = {d: n for (pid, d), n in names.items() if pid == p.id and (pid, d) not in w.away}
        for day in range(-1, 7):
            if day in mine or day + 1 in mine:
                rest = rest_hours(w, p, day, mine.get(day), mine.get(day + 1))
                if rest is not None and rest < s.min_rest:
                    out.append(f"{p.id} has {rest:g} hours of rest between the shifts of {_day_name(day)} "
                               f"and {_day_name(day + 1)}, the rule is {s.min_rest}.")
        late = sum(n in LATE for n in mine.values())
        if late > s.max_late_nights:
            out.append(f"{p.id} has {late} late nights, the rule is {s.max_late_nights}.")
        extra = sum(d not in p.days and n != "rest" for d, n in mine.items())
        if extra > extra_shifts:
            out.append(f"{p.id} has {extra} extra shifts, the rule is {extra_shifts}.")
    return out
