"""Puts the retirements in the order that keeps clinics working first and wastes the least money second."""
from bisect import bisect_left
from dataclasses import dataclass, field
from datetime import date, timedelta

from .model import PlanError, System, Workspace, add_months
from .survivors import Choice, choose, clinics, people, retiring

HORIZON_DAYS = 4 * 365
MAX_RETIRING = 20
BEAM = 1_000
BEAM_LARGE = 120


@dataclass
class Item:
    id: str
    hours: float
    clinics: int
    waits_for: list[str]
    contract_end: date
    notice_by: date
    locked_money: int
    work_done: date
    off: date
    outcome: str  # ends, renews, bridged, gap
    money: int
    paid_until: date
    gap_days: int
    slack_days: int


@dataclass
class Plan:
    order: list[str]
    items: dict[str, Item]
    choices: dict[str, Choice]
    money: int
    contractor_money: int
    clinic_days: int
    proven: bool
    unprotected: list[str] = field(default_factory=list)


@dataclass
class _Job:
    s: System
    minutes: int
    wait: int
    sites: int
    end: date
    notice_by: date
    locked: int
    before: int = 0  # bit mask of jobs whose work comes first
    protected: bool = False
    weight: int = 1


def _calendar(ws: Workspace) -> list[int]:
    """Minutes of project work available up to the end of each day."""
    lost = {d - timedelta(d.weekday()) for d in ws.lost_weeks}
    out, total, helped, helping = [], 0, 0, None
    for n in range(HORIZON_DAYS):
        day = ws.as_of + timedelta(n)
        week = day - timedelta(day.weekday())
        if day.weekday() < 5 and week not in lost:
            if week != helping and helped < ws.contractor_weeks:
                helping, helped = week, helped + 1
            hours = ws.team_hours + (ws.contractor_hours if week == helping else 0)
            total += hours * 12  # a fifth of the week, in minutes
        out.append(total)
    return out


def _contract(ws: Workspace, s: System) -> tuple[date, date, int]:
    """Contract end that still counts, last day for notice, and money already lost to a missed notice date."""
    end, locked, first, n = s.contract_end, 0, s.contract_end, 0
    if s.notice == "none":
        while end - timedelta(s.notice_days) < ws.as_of:
            n += 1
            end = add_months(first, n * s.term_months)
            # A term that began before the plan started is history, not a cost of this plan.
            if add_months(first, (n - 1) * s.term_months) >= ws.as_of:
                locked += _term_cost(s)
    return end, end - timedelta(s.notice_days), locked


def _term_cost(s: System) -> int:
    return round(s.annual_cost * s.term_months / 12)


def _bridge_cost(ws: Workspace, s: System, months: int) -> int:
    return round(s.annual_cost / 12 * months * (1 + ws.bridge_uplift_pct / 100))


def months_past(end: date, off: date) -> int:
    n = 0
    while add_months(end, n) < off:
        n += 1
    return n


def _outcome(ws: Workspace, j: _Job, off: date) -> tuple[str, int, date, int]:
    """What the contract does when the system is off on this day: outcome, money, paid until, days without it.

    A notice that is not sent yet is only safe with some days to spare. Once it is sent, the real date counts.
    """
    s = j.s
    needed = off + timedelta(ws.spare_days) if s.notice == "none" and s.status != "off" else off
    if needed <= j.end:
        return "ends", 0, j.end, 0
    months = months_past(j.end, needed)
    if s.notice == "sent":
        covered = min(months, s.bridge_months)
        until = add_months(j.end, covered)
        gap = max(0, (off - until).days)
        return ("gap" if gap else "bridged"), _bridge_cost(ws, s, covered), until, gap
    terms = -(-months // s.term_months)
    renew = terms * _term_cost(s)
    if months <= s.bridge_months and _bridge_cost(ws, s, months) <= renew:
        return "bridged", _bridge_cost(ws, s, months), add_months(j.end, months), 0
    return "renews", renew, add_months(j.end, terms * s.term_months), 0


def _people_left(ws: Workspace, s: System) -> int:
    if s.status == "live":
        return people(ws, s)
    # Marked as moved, but whoever still signs in has not moved and is work again.
    if s.status == "moved" and ws.sign_ins and s.id in ws.sign_ins.systems:
        return ws.sign_ins.systems[s.id].recent_people
    return 0


def _jobs(ws: Workspace, choices: dict[str, Choice]) -> tuple[list[_Job], dict[str, list[str]]]:
    gone = retiring(ws, choices)
    active = [s for s in gone if s.status != "off"]
    if len(active) > MAX_RETIRING:
        raise PlanError(f"{len(active)} systems would be retired at once. The planner orders up to {MAX_RETIRING}: "
                        "set some functions to keep both for now.")
    place = {s.id: i for i, s in enumerate(active)}
    jobs, waits = [], {}
    for s in gone:
        end, notice_by, locked = _contract(ws, s)
        users = [o for o in ws.systems if s.id in o.needs and o.status != "off"]
        first = [o for o in users if o.id in place and not o.repoint_early]
        minutes = _people_left(ws, s) * ws.minutes_per_person
        if s.status == "live":
            minutes += 60 * (s.move_hours + sum(o.repoint_hours for o in users if o not in first))
        waits[s.id] = [o.id for o in first] if s.status != "off" else []
        jobs.append(_Job(s, minutes, s.wait_days if s.status == "live" else 0, max(1, clinics(ws, s)), end, notice_by,
                         locked, sum(1 << place[o.id] for o in first) if s.id in place else 0, s.id in ws.protect and s.notice == "none",
                         1 if s.mfa else 3 if s.patient_data else 2))
    return jobs, waits


def _check_circles(ws: Workspace, waits: dict[str, list[str]]) -> None:
    done: set[str] = set()

    def visit(node: str, path: list[str]) -> None:
        if node in path:
            names = [ws.system(i).name for i in path[path.index(node):] + [node]]
            raise PlanError(f"These systems need each other in a circle: {' needs '.join(reversed(names))}. "
                            "Repoint one of them early to break it.")
        if node not in done:
            for n in waits.get(node, []):
                visit(n, path + [node])
            done.add(node)

    for n in waits:
        visit(n, [])


def _solve(ws: Workspace, jobs: list[_Job], cal: list[int], beam: int, protect: bool) -> tuple[list, bool] | None:
    """Works through sets of finished jobs, keeping the best order for each set.

    Once the set is fixed so is the date the team gets free, so only the off dates that a later system still waits
    for can tell two orders of the same set apart. Those dates are part of the key.
    """
    n = len(jobs)
    waited = [j for j in range(n) if jobs[j].before]
    cost_cache: dict[tuple[int, int], tuple] = {}

    def finish(minutes: int) -> int:
        day = bisect_left(cal, minutes) if minutes else 0
        if day >= HORIZON_DAYS:
            raise PlanError("The work does not fit in four years. Raise the team hours or keep more systems.")
        return day

    def short(i: int, off: int) -> int:
        """Days missing from the reserve of a notice that is already sent."""
        if jobs[i].s.notice == "none":
            return 0
        return jobs[i].sites * max(0, off + ws.spare_days - (jobs[i].end - ws.as_of).days)

    def cost(i: int, off: int) -> tuple | None:
        if (i, off) not in cost_cache:
            kind, money, _, gap = _outcome(ws, jobs[i], ws.as_of + timedelta(off))
            bad = protect and jobs[i].protected and kind != "ends"
            cost_cache[i, off] = None if bad else (gap * jobs[i].sites, money, short(i, off), off * jobs[i].weight)
        return cost_cache[i, off]

    level: dict[tuple, tuple] = {(0, (0,) * len(waited)): (0, 0, 0, 0, ())}
    minutes_of = {0: 0}
    proven = True
    for _ in range(n):
        nxt: dict[tuple, tuple] = {}
        for (mask, pending), (gap, money, thin, tie, path) in level.items():
            for i, job in enumerate(jobs):
                if mask >> i & 1 or job.before & ~mask:
                    continue
                new = mask | 1 << i
                total = minutes_of.setdefault(new, minutes_of[mask] + job.minutes)
                done = finish(total)
                hold = pending[waited.index(i)] if job.before else 0
                off = max(done + job.wait, hold)
                price = cost(i, off)
                if price is None:
                    continue
                dates = []
                for slot, w in enumerate(waited):
                    due = max(pending[slot], off) if jobs[w].before >> i & 1 else pending[slot]
                    earliest = bisect_left(cal, total + jobs[w].minutes) + jobs[w].wait
                    dates.append(0 if new >> w & 1 or due <= earliest else due)
                value = (gap + price[0], money + price[1], thin + price[2], tie + price[3], path + ((i, done, off),))
                key = (new, tuple(dates))
                if key not in nxt or value < nxt[key]:
                    nxt[key] = value
        if not nxt:
            return None
        if len(nxt) > beam:
            proven = False
            nxt = dict(sorted(nxt.items(), key=lambda kv: kv[1])[:beam])
        level = nxt
    return list(min(level.values())[4]), proven


def _clinic_days(ws: Workspace, jobs: list[_Job], path: list) -> int:
    return sum(_outcome(ws, jobs[i], ws.as_of + timedelta(off))[3] * jobs[i].sites for i, _, off in path)


def make_plan(ws: Workspace, choices: dict[str, Choice] | None = None) -> Plan:
    choices = choices or choose(ws)
    everything, waits = _jobs(ws, choices)
    _check_circles(ws, waits)
    jobs = [j for j in everything if j.s.status != "off"]
    cal = _calendar(ws)
    if any(j.minutes for j in jobs) and not cal[-1]:
        raise PlanError("There are no team hours to do the work. Set the team hours per week above zero.")
    beam = BEAM if len(jobs) <= 12 else BEAM_LARGE
    path, proven = _solve(ws, jobs, cal, beam, False)
    unprotected = []
    if any(j.protected for j in jobs):
        pinned = _solve(ws, jobs, cal, beam, True)
        if pinned and _clinic_days(ws, jobs, pinned[0]) <= _clinic_days(ws, jobs, path):
            path, proven = pinned
    steps = [(jobs[i], done, off) for i, done, off in path]
    steps += [(j, 0, 0) for j in everything if j.s.status == "off"]
    items = {}
    for j, done, off_day in steps:
        off = ws.as_of + timedelta(off_day)
        kind, money, until, gap = _outcome(ws, j, off)
        items[j.s.id] = Item(j.s.id, j.minutes / 60, j.sites, waits[j.s.id], j.end, j.notice_by, j.locked,
                             ws.as_of + timedelta(done), off, kind, money, until, gap, (j.end - off).days)
        if j.protected and kind != "ends":
            unprotected.append(j.s.id)
    contractor = _contractor_weeks_used(ws, cal) * ws.contractor_hours * ws.contractor_rate
    return Plan([j.s.id for j, _, _ in steps if j.s.status != "off"], items, choices,
                sum(i.money + i.locked_money for i in items.values()) + contractor, contractor,
                sum(i.gap_days * i.clinics for i in items.values()), proven, unprotected)


def _contractor_weeks_used(ws: Workspace, cal: list[int]) -> int:
    return ws.contractor_weeks if ws.contractor_hours and cal[-1] else 0
