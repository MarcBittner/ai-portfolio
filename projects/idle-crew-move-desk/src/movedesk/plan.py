"""Finds the crew moves that save the most, when only so many haul trucks can run in a day."""
import math
from dataclasses import dataclass, field, replace

from .check import Crew, Settings, plural, short
from .tables import Data, Workdays, miles

WINDOW = 10            # working days that are costed: two weeks
SOON = 5               # crews that come free within this many working days are planned
ROAD = 1.2             # road miles per straight mile
MILES_A_DAY = 400      # road miles a loaded lowboy covers in a day
LONGEST = 500          # working days a job may take; more is a typing error in the tons
MAX_TRIES = 60_000
CAN_MOVE = {"finished", "early", "free", "moving", "ok"}
WORTH = {"early": 2, "ok": 2}  # a crew still at work is not moved for a single day


@dataclass
class Leg:
    job: str
    haul: range
    start: int
    end: int
    miles: float


@dataclass
class Run:
    idle: int = 0
    late: int = 0
    miles: float = 0
    legs: list[Leg] = field(default_factory=list)


@dataclass
class Move:
    crew: str
    kind: str                 # "pull": own next job sooner; "take": a job of another crew; "book": a job nobody has
    job: str
    donor: str | None
    wait: int                 # days the load-out waits for a truck
    run: Run
    donor_run: Run | None
    idle_saved: int = 0
    late_saved: int = 0
    extra_miles: float = 0
    value: float = 0
    hauls: dict[int, int] = field(default_factory=dict)

    @property
    def id(self):
        return f"{self.crew}|{self.kind}|{self.job}|{self.wait}"

    @property
    def leg(self):
        return self.run.legs[0]


def road(a, b):
    return miles(*a, *b) * ROAD


def haul_days(road_miles):
    return 0 if road_miles < 1 else math.ceil(road_miles / MILES_A_DAY)


def spot(data, job):
    return data.jobs[job]["lat"], data.jobs[job]["lon"]


def simulate(crew: Crew, stops, data: Data) -> Run:
    """Walks one crew through its jobs. `stops` holds (job, earliest start, promised start or None, working days)."""
    run, free, site = Run(), crew.free, crew.site

    def clamp(day):
        return min(max(day, 0), WINDOW)

    for job, earliest, promised, days in stops:
        far = road(site, spot(data, job)) if site else 0.0
        travel = haul_days(far)
        start = max(free + travel, earliest)
        while start in crew.off:
            start += 1
        run.legs.append(Leg(job, range(start - travel, start), start, start, far))
        run.idle += clamp(start) - clamp(free)
        run.miles += far
        if promised is not None:
            run.late += max(0, start - promised)
        end, worked = start, 1
        while worked < days:
            end += 1
            worked += end not in crew.off
        run.legs[-1].end = end
        free, site = end + 1, spot(data, job)
    run.idle += WINDOW - clamp(free)
    return run


class Planner:
    def __init__(self, data: Data, cfg: Settings, wd: Workdays, crews: list[Crew]):
        self.data, self.cfg, self.wd = data, cfg, wd
        self.crews = {c.name: c for c in crews}
        self.left = {r["job"]: max(0.0, r["contracted"] - r["crushed"]) for r in data.query("SELECT * FROM job_progress")}
        self.base = {c.name: simulate(c, self.stops(c), data) for c in crews if c.free is not None}
        self.booked = {e["job"] for e in data.calendar}
        self.usage: dict[int, int] = {}
        for c in crews:
            run = self.base.get(c.name)
            if run is None and c.site:  # nobody knows when this crew is done, so its hauls count as booked
                until = wd.last(c.current["end"]) + 1 if c.current else 0
                run = simulate(replace(c, free=until), self.stops(c), data)
            for leg in run.legs if run else []:
                for day in leg.haul:
                    self.usage[day] = self.usage.get(day, 0) + 1

    def ready(self, job):
        day = self.data.jobs[job]["ready"]
        return None if day is None else max(0, self.wd.index(day))

    def days(self, job, crew):
        """Working days this crew needs, at the pace of its last five logged days."""
        return min(LONGEST, max(1, math.ceil(self.left[job] / crew.rate - 1e-9))) if crew.rate else None

    def stop(self, e, crew, sooner=False):
        planned, ready = self.wd.index(e["start"]), self.ready(e["job"])
        days = self.days(e["job"], crew) or self.wd.last(e["end"]) - planned + 1
        return e["job"], ready if sooner and ready is not None else planned, planned, days

    def stops(self, crew, sooner=False, without=None):
        return [self.stop(e, crew, sooner) for e in crew.upcoming if e["job"] != without]

    def slip(self, crew):
        """Working days this crew's next job starts after its booked day, if nothing is changed."""
        return self.base[crew.name].legs[0].start - self.wd.index(crew.upcoming[0]["start"])

    def options(self, crew: Crew):
        """All moves this crew could make, and the jobs near it that are blocked, with the reason."""
        out, blocked = [], []
        if crew.code not in CAN_MOVE or crew.free is None or crew.free > SOON or not crew.rate or not crew.site:
            return out, blocked
        jobs = []
        if crew.upcoming:
            nxt = crew.upcoming[0]
            planned, ready = self.wd.index(nxt["start"]), self.ready(nxt["job"])
            if ready is None or ready >= planned:
                when = "has no ready date" if ready is None else f"is not ready before {short(self.wd.day(ready))}"
                blocked.append((nxt["job"], f"Its own next job. The site {when}, so it cannot start sooner."))
            else:
                jobs.append(("pull", nxt["job"], None, planned))
        for other in self.crews.values():
            run = self.base.get(other.name)
            if other is not crew and run and run.legs and (slip := self.slip(other)) > 0:
                jobs.append(("take", other.upcoming[0]["job"], other, run.legs[0].start - slip))
        jobs += [("book", j, None, None) for j in self.data.jobs if j not in self.booked and self.left[j] > 0]
        for kind, job, donor, planned in jobs:
            ready = self.ready(job)
            if ready is None or ready >= WINDOW:
                when = "has no ready date" if ready is None else f"is not ready before {short(self.wd.day(ready))}"
                blocked.append((job, f"The site {when}."))
                continue
            for wait in range(3):
                move = self.cost(crew, kind, job, donor, planned, ready, wait)
                if move.value > 0 and (kind == "take" or move.idle_saved >= WORTH.get(crew.code, 1)):
                    out.append(move)
        return out, blocked

    def cost(self, crew, kind, job, donor, planned, ready, wait):
        first = max(ready, crew.free + wait + haul_days(road(crew.site, spot(self.data, job))))
        stops = self.stops(crew, sooner=True) if kind == "pull" else [(job, 0, planned, self.days(job, crew)), *self.stops(crew)]
        stops[0] = (job, first, *stops[0][2:])
        run, before = simulate(crew, stops, self.data), self.base[crew.name]
        m = Move(crew.name, kind, job, donor.name if donor else None, wait, run, None)
        idle, late, far = before.idle - run.idle, before.late - run.late, run.miles - before.miles
        hauls = [(before, -1), (run, 1)]
        if donor:
            m.donor_run = simulate(donor, self.stops(donor, without=job), self.data)
            was = self.base[donor.name]
            idle += was.idle - m.donor_run.idle
            late += was.late - m.donor_run.late
            far += m.donor_run.miles - was.miles
            hauls += [(was, -1), (m.donor_run, 1)]
        m.idle_saved, m.late_saved, m.extra_miles = idle, late, far
        m.value = idle * self.cfg.idle_cost + late * self.cfg.late_cost - far * self.cfg.mile_cost
        for r, sign in hauls:
            for leg in r.legs:
                for day in leg.haul:
                    m.hauls[day] = m.hauls.get(day, 0) + sign
        return m

    def fits(self, usage, relief=None):
        """No day of the next five may need more trucks than there are, or more than were booked on it before."""
        return all(n - (relief or {}).get(day, 0) <= max(self.cfg.trucks, self.usage.get(day, 0))
                   for day, n in usage.items() if day < SOON)

    def best(self, options):
        """Tries the combinations, best value first, and drops a branch that can no longer win."""
        names = sorted(options, key=lambda n: -max(m.value for m in options[n]))
        ranked = [sorted(options[n], key=lambda m: (-m.value, m.wait, m.job)) for n in names]
        rest = [0.0] * (len(names) + 1)
        for i in range(len(names) - 1, -1, -1):
            rest[i] = rest[i + 1] + ranked[i][0].value
        # A later crew can give a booked haul back, so a full day only ends a branch when no later crew could.
        relief = [{} for _ in range(len(names) + 1)]
        for i in range(len(names) - 1, -1, -1):
            back = {day: max(-m.hauls.get(day, 0) for m in ranked[i]) for day in range(SOON)}
            relief[i] = {day: relief[i + 1].get(day, 0) + max(0, n) for day, n in back.items()}
        found, top, tries = [], 0.0, 0

        def walk(i, chosen, value, usage, taken):
            nonlocal found, top, tries
            if value > top + 1e-6 and self.fits(usage):
                found, top = list(chosen), value
            if i == len(names) or value + rest[i] <= top + 1e-6 or tries > MAX_TRIES:
                return
            for m in ranked[i]:
                tries += 1
                if m.job in taken or m.donor in taken or m.crew in taken:
                    continue
                after = dict(usage)
                for day, add in m.hauls.items():
                    after[day] = after.get(day, 0) + add
                if not self.fits(after, relief[i + 1]):
                    continue
                claimed = {m.job, m.crew} | ({m.donor} if m.donor else set())
                walk(i + 1, [*chosen, m], value + m.value, after, taken | claimed)
            walk(i + 1, chosen, value, usage, taken)

        walk(0, [], 0.0, self.usage, frozenset())
        return found, top, tries <= MAX_TRIES


def make_plan(data: Data, cfg: Settings, wd: Workdays, crews: list[Crew]):
    planner = Planner(data, cfg, wd, crews)
    options, blocked = {}, {}
    for c in crews:
        out, no = planner.options(c)
        if out:
            options[c.name] = out
        if no and c.free is not None and c.code in CAN_MOVE and planner.base[c.name].idle:
            blocked[c.name] = no
    chosen, value, complete = planner.best(options)
    chosen.sort(key=lambda m: (m.leg.haul.start, -m.value))
    more = Planner(data, Settings(**{**cfg.__dict__, "trucks": cfg.trucks + 1}), wd, crews)
    _, with_one_more, _ = more.best(options)
    return {"planner": planner, "moves": chosen, "value": value, "complete": complete, "options": options,
            "blocked": blocked, "truck_worth": max(0.0, with_one_more - value)}


def losers(plan, move, limit=3):
    """The other jobs this crew could go to, and why each was not picked."""
    out, seen = [], {move.job}
    taken = {m.job: m.crew for m in plan["moves"]}
    for m in sorted(plan["options"][move.crew], key=lambda m: -m.value):
        if m.job in seen or len(out) == limit:
            continue
        seen.add(m.job)
        if m.job in taken:
            why = f"{taken[m.job]} gets it, which saves more in total."
        elif m.value > move.value:
            why = "Worth more for this crew alone, but there is no truck for it, or the total of all moves would be lower."
        else:
            why = f"Saves {move.value - m.value:,.0f} less."
        out.append((m.job, why))
    return out + plan["blocked"].get(move.crew, [])[: max(0, limit + 1 - len(out))]


def reasons(plan, move, data, cfg, wd):
    leg, planner = move.leg, plan["planner"]
    lines = []
    if move.kind == "pull":
        booked, ready = short(planner.crews[move.crew].upcoming[0]["start"]), data.jobs[move.job]["ready"]
        site = f"has been ready since {short(ready)}" if ready <= cfg.today else f"is ready on {short(ready)}"
        lines.append(f"Its own next job was booked from {booked}, but the site {site}.")
    elif move.kind == "take":
        slip = plural(planner.slip(planner.crews[move.donor]), "day")
        lines.append(f"{move.donor} is booked for this job, but would start it {slip} late.")
    else:
        lines.append("The site is ready and no crew is booked for it.")
    if move.wait:
        lines.append(f"It waits {plural(move.wait, 'day')} for a truck. That order gives the best total of all moves.")
    later = move.run.late - planner.base[move.crew].late
    if move.kind != "pull" and later > 0:
        lines.append(f"Its own booked work then starts {plural(later, 'day')} late in total. That cost is taken off.")
    if move.donor and (more := move.donor_run.idle - planner.base[move.donor].idle) > 0:
        lines.append(f"{move.donor} then has {plural(more, 'idle day')} more in the next two weeks. That cost is taken off.")
    start = short(wd.day(leg.start))
    if leg.haul:
        lines.append(f"{leg.miles:,.0f} road miles. Hauls {short(wd.day(leg.haul.start))}, crushes from {start}.")
    else:
        lines.append(f"The same site, so there is no haul. Crushes from {start}.")
    return lines
