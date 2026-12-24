"""Plays a ticket log again under a coverage plan and counts the working hours staff lose."""

from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from .tables import IMPACT, Data, Person, Site, Ticket

EVENING = timedelta(hours=2)
GET_GOING = timedelta(minutes=20)
REST = timedelta(hours=11)
APPROVAL_AT = time(16, 0)
ROTA_MIN = 4
EARLIEST, LATEST = 7, 12
ONE_TICKET = 0.6
MOST = 0.8
TAIL_DAYS = 28
VENDOR_SKILLS = frozenset({"device", "access", "app"})
DESK = Person("Outside desk", "Europe/London", time(8, 0), time(14, 0), VENDOR_SKILLS, False, False)
HIRE = Person("London specialist", "Europe/London", time(9, 0), time(17, 0), VENDOR_SKILLS, True, True)
NIGHT_LINE = "Outside night line"


@dataclass(frozen=True)
class Plan:
    starts: dict[str, str] = field(default_factory=dict)
    desk: bool = False
    hire: bool = False
    after: str = "none"  # none, team or vendor
    page_people: int = 5
    vendor_donor: bool = False
    approval: str = "all"
    reply_hours: float = 8
    goal: float = 40
    budget: float = 60_000


@dataclass
class Done:
    ticket: Ticket
    ready: datetime
    picked: datetime | None = None
    solved: datetime | None = None
    by: str = ""
    lost: float = 0.0
    waited: float = 0.0
    paged: bool = False

    def solved_at(self, zone: str) -> str:
        return stamp(self.solved, zone) if self.solved else "never"


@dataclass
class Replay:
    tickets: list[Done]
    pages: dict[str, int]
    exposed: list[str]


def stamp(at: datetime, zone: str) -> str:
    local = at.astimezone(ZoneInfo(zone))
    return f"{local:%a} {local.day} {local:%b %H:%M}"


def _days(first: datetime, last: datetime, zone: str):
    day, end = first.astimezone(ZoneInfo(zone)).date(), last.astimezone(ZoneInfo(zone)).date()
    while day <= end:
        yield day
        day += timedelta(days=1)


def _utc(day: date, at: time, zone: str) -> datetime:
    return datetime.combine(day, at, ZoneInfo(zone)).astimezone(UTC)


def _spans(first: datetime, last: datetime, zone: str, start: time, end: time) -> list[list[datetime]]:
    return [[_utc(d, start, zone), _utc(d, end, zone)] for d in _days(first, last, zone) if d.weekday() < 5]


def moved(person: Person, start: str | None) -> Person:
    if not start:
        return person
    new = datetime.strptime(start, "%H:%M")
    length = datetime.combine(date(2000, 1, 1), person.end) - datetime.combine(date(2000, 1, 1), person.start)
    end = new + length
    return replace(person, start=new.time(), end=end.time() if end.date() == new.date() else time(23, 59))


def staff(data: Data, plan: Plan) -> list[Person]:
    people = [moved(p, plan.starts.get(p.name)) for p in data.team]
    return people + ([HIRE] if plan.hire else []) + ([DESK] if plan.desk else [])


def _working(spans: list[list[datetime]], a: datetime, b: datetime) -> float:
    """Hours of a site's working day between two moments."""
    return sum(max(timedelta(0), min(b, e) - max(a, s)).total_seconds() for s, e in spans if s < b and e > a) / 3600


def _lost_until(site_spans, opened: datetime, solved: datetime) -> float:
    inside = any(s <= opened < e for s, e in site_spans)
    evening = 0.0
    if not inside:
        end = min(solved, opened + EVENING)
        evening = (end - opened).total_seconds() / 3600 - _working(site_spans, opened, end)
    return evening + _working(site_spans, opened, solved)


def replay(data: Data, plan: Plan) -> Replay:
    first = data.first - timedelta(days=1)
    horizon = max(t.opened for t in data.tickets) + timedelta(days=TAIL_DAYS)
    people = staff(data, plan)
    shifts = {p.name: _spans(first, horizon, p.zone, p.start, p.end) for p in people}
    site_days = {s.name: _spans(first, horizon, s.zone, s.start, s.end) for s in data.sites.values()}
    rota = [p for p in people if p.on_call] if plan.after == "team" else []
    monday = data.first.date() - timedelta(days=data.first.date().weekday())

    def ready(t: Ticket) -> datetime:
        if t.kind != "new app" or (plan.approval == "donor" and not t.donor):
            return t.opened
        zone = data.team[0].zone
        return next(at for d in _days(t.opened, horizon, zone) if d.weekday() < 5
                    for at in [_utc(d, APPROVAL_AT, zone)] if at >= t.opened)

    def may(p: Person, t: Ticket) -> bool:
        skill = "app" if t.kind == "new app" else t.kind
        return skill in p.skills and (p.donor or not t.donor or (p is DESK and plan.vendor_donor))

    done = {t.id: Done(t, ready(t)) for t in data.tickets}
    order = {p.name: i for i, p in enumerate(people)}
    free = dict.fromkeys(shifts, first)
    pages: Counter[str] = Counter()
    line_free = first
    waiting: list[Done] = []
    arrivals = sorted(done.values(), key=lambda d: d.ready)
    # Only at these moments can somebody new take a ticket: an arrival, a shift that opens, a person who gets free.
    moments = sorted({d.ready for d in arrivals} | {s for spans in shifts.values() for s, _ in spans})

    def on_shift(name: str, at: datetime) -> int | None:
        spans = shifts[name]
        i = bisect_right(spans, at, key=lambda x: x[0]) - 1
        return i if i >= 0 and at < spans[i][1] else None

    def work(name: str, i: int, at: datetime, minutes: int) -> datetime:
        left = timedelta(minutes=minutes)
        spans = shifts[name]
        while True:
            start = max(at, spans[i][0])
            if start + left <= spans[i][1]:
                return start + left
            left -= max(timedelta(0), spans[i][1] - start)
            i += 1
            if i == len(spans):
                return horizon

    def wake(at: datetime) -> None:
        if at < horizon:
            moments.insert(bisect_right(moments, at, lo=m), at)

    def page(d: Done, at: datetime) -> bool:
        nonlocal line_free
        t = d.ticket
        if plan.after == "none" or t.impact != "blocked" or t.people < plan.page_people:
            return False
        if plan.after == "vendor":
            if t.donor and not plan.vendor_donor:
                return False
            d.by, begin = NIGHT_LINE, max(at + GET_GOING, line_free)
            line_free = d.solved = begin + timedelta(minutes=t.minutes)
        else:
            if not rota:
                return False
            person = rota[((at.date() - monday).days // 7) % len(rota)]
            if t.donor and not person.donor:
                return False
            d.by, begin = person.name, max(at + GET_GOING, free[person.name])
            d.solved = free[person.name] = begin + timedelta(minutes=t.minutes)
            pages[person.name] += 1
            back = d.solved + REST
            for span in shifts[person.name]:
                if span[1] > d.solved and span[0] < back:
                    span[0] = min(back, span[1])
                    wake(span[0])
        d.picked, d.paged = begin, True
        return True

    a = m = 0
    while m < len(moments):
        now = moments[m]
        m += 1
        while a < len(arrivals) and arrivals[a].ready <= now:
            d = arrivals[a]
            a += 1
            covered = any(may(p, d.ticket) and on_shift(p.name, now) is not None for p in people)
            if covered or not page(d, now):
                waiting.append(d)
        waiting.sort(key=lambda d: (-IMPACT[d.ticket.impact] * d.ticket.people, d.ready))
        for d in list(waiting):
            able = [(p.donor, order[p.name], p.name, i) for p in people
                    if may(p, d.ticket) and free[p.name] <= now and (i := on_shift(p.name, now)) is not None]
            if not able:
                continue
            # People without donor clearance go first, so that those who have it stay free for what only they may do.
            _, _, name, i = min(able)
            d.by, d.picked = name, now
            end = work(name, i, now, d.ticket.minutes)
            d.solved = end if end < horizon else None
            free[name] = end
            waiting.remove(d)
            wake(end)

    for d in done.values():
        spans = site_days[d.ticket.site]
        until = d.solved or horizon
        d.lost = IMPACT[d.ticket.impact] * d.ticket.people * _lost_until(spans, d.ticket.opened, until)
        d.waited = _working(spans, d.ticket.opened, d.picked or horizon)
    exposed = [d.ticket.id for d in done.values() if d.ticket.donor and d.by in (DESK.name, NIGHT_LINE)]
    return Replay(list(done.values()), dict(pages), exposed)


def cost(data: Data, plan: Plan) -> float:
    return (data.costs["desk"] * plan.desk + data.costs["hire"] * plan.hire
            + (data.costs[plan.after] if plan.after != "none" else 0))


def broken_rules(data: Data, plan: Plan, exposed: list[str]) -> dict[str, str]:
    out = {}
    if plan.after == "team":
        n = sum(p.on_call for p in staff(data, plan))
        if n < ROTA_MIN:
            out["rota"] = (f"The on-call rota has {n} {'person' if n == 1 else 'people'}. With fewer than {ROTA_MIN}, "
                           "each one is on call too often.")
    if plan.vendor_donor and (plan.desk or plan.after == "vendor"):
        out["donor"] = (f"An outside firm would open donor records, {len(exposed)} "
                        f"{'time' if len(exposed) == 1 else 'times'} in this log.")
    return out


def most_from(gains: list[float], saved: float) -> int:
    """The fewest tickets that together give most of what a step gives back."""
    sofar = 0.0
    for n, gain in enumerate(sorted(gains, reverse=True), 1):
        sofar += gain
        if sofar >= MOST * saved:
            return n
    return len(gains)


def total(r: Replay) -> float:
    return sum(d.lost for d in r.tickets)


def _tell(d: Done, site: Site) -> dict:
    t = d.ticket
    return {"id": t.id, "opened": stamp(t.opened, site.zone), "site": t.site, "what": t.what, "kind": t.kind,
            "impact": t.impact, "people": t.people, "minutes": t.minutes, "donor": t.donor, "by": d.by,
            "picked": stamp(d.picked, site.zone) if d.picked else None, "solved": stamp(d.solved, site.zone)
            if d.solved else None, "lost": round(d.lost, 1), "waited": round(d.waited, 1), "paged": d.paged,
            "approvalWait": d.ready > t.opened, "rating": t.rating}


def summarise(data: Data, plan: Plan) -> dict:
    r = replay(data, plan)
    today = replay(data, Plan())
    before = {d.ticket.id: d for d in today.tickets}
    sites = []
    for s in data.sites.values():
        mine = [d for d in r.tickets if d.ticket.site == s.name]
        rated = [d.ticket.rating for d in mine if d.ticket.rating]
        lost = sum(d.lost for d in mine)
        waits = sorted(d.waited for d in mine if d.ticket.impact == "blocked")
        sites.append({"site": s.name, "staff": s.staff, "tickets": len(mine), "lost": round(lost, 1),
                      "today": round(sum(before[d.ticket.id].lost for d in mine), 1),
                      "rate": round(lost / data.weeks / s.staff * 100, 1), "wait": round(waits[len(waits) // 2], 1)
                      if waits else 0, "rating": round(sum(rated) / len(rated), 1) if rated else None})
    met = [d.waited <= plan.reply_hours for d in r.tickets]
    spent = cost(data, plan)
    breaks = list(broken_rules(data, plan, r.exposed).values())
    over = [s["site"] for s in sites if s["rate"] > plan.goal]
    code = "rules" if breaks else "budget" if spent > plan.budget else "gap" if over else "ok"
    bands = []
    for label, low, high in (("under 1 hour", -1, 1), ("1 to 4 hours", 1, 4), ("over 4 hours", 4, 1e9)):
        got = [d.ticket.rating for d in today.tickets
               if d.ticket.rating and low <= d.lost / d.ticket.people < high]
        bands.append({"label": label, "count": len(got), "rating": round(sum(got) / len(got), 1) if got else None})
    worst = sorted(r.tickets, key=lambda d: -d.lost)
    return {
        "code": code, "over": over, "breaks": breaks, "cost": spent, "lost": round(total(r), 1),
        "today": round(total(today), 1), "weeks": round(data.weeks, 1), "sites": sites,
        "replyMet": sum(met) / len(met), "bands": bands, "pages": r.pages,
        "tickets": [_tell(d, data.sites[d.ticket.site]) | {"today": round(before[d.ticket.id].lost, 1)} for d in worst],
        "strip": strip(data, plan),
    }


def strip(data: Data, plan: Plan) -> list[dict]:
    """The hours of one Wednesday in UTC, before and after each clock change inside the log."""
    first = data.first.date()
    wednesdays = [first + timedelta(days=(2 - first.weekday()) % 7 + 7 * w) for w in range(max(1, round(data.weeks)))]
    out, seen = [], None
    for day in wednesdays:
        def row(name, zone, start, end, kind, day=day):
            a, b = _utc(day, start, zone), _utc(day, end, zone)
            zero = datetime.combine(day, time(0), UTC)
            return {"name": name, "kind": kind, "local": f"{start:%H:%M} to {end:%H:%M}",
                    "from": (a - zero).total_seconds() / 3600, "to": (b - zero).total_seconds() / 3600}
        rows = [row(s.name, s.zone, s.start, s.end, "site") for s in data.sites.values()]
        rows += [row(p.name, p.zone, p.start, p.end, "outside" if p is DESK else "team") for p in staff(data, plan)]
        key = [(x["from"], x["to"]) for x in rows]
        if key != seen:
            out.append({"day": f"{day:%a} {day.day} {day:%b}", "rows": rows})
            seen = key
    return out


def _with(plan: Plan, change: dict) -> Plan:
    return replace(plan, **change)


def advise(data: Data, plan: Plan) -> list[dict]:
    """Each single change, tried on the same log. What rests on one ticket or breaks a rule goes last."""
    base = {d.ticket.id: d.lost for d in replay(data, plan).tickets}
    now, now_cost = sum(base.values()), cost(data, plan)
    already = broken_rules(data, plan, [])
    tries: list[tuple[str, str, dict]] = []
    for p in data.team:
        current = plan.starts.get(p.name) or f"{p.start:%H:%M}"
        hours = [h for h in (f"{n:02}:00" for n in range(EARLIEST, LATEST + 1)) if h != current]
        options = [(h, {"starts": plan.starts | {p.name: h}}) for h in hours]
        best = min(options, key=lambda o: total(replay(data, _with(plan, o[1]))))
        tries.append(("start", f"{p.name} starts at {best[0]} instead of {current}", best[1]))
    if plan.approval == "all":
        tries.append(("rule", "Approve new apps only when they touch donor records", {"approval": "donor"}))
    if not plan.desk:
        tries.append(("desk", "Add an outside desk for European mornings", {"desk": True}))
    if not plan.hire:
        tries.append(("hire", "Hire a specialist in London", {"hire": True}))
    for value, text in (("team", "Start an on-call rota of your own"), ("vendor", "Buy an outside night line")):
        if plan.after != value:
            tries.append(("after", text, {"after": value}))
    out = []
    for kind, text, change in tries:
        new = _with(plan, change)
        r = replay(data, new)
        saved = now - total(r)
        extra = cost(data, new) - now_cost
        top = max(r.tickets, key=lambda d: base[d.ticket.id] - d.lost)
        gain = base[top.ticket.id] - top.lost
        year = saved / data.weeks * 52
        out.append({"kind": kind, "text": text, "change": change, "saved": round(saved, 1), "cost": extra,
                    "perHour": round(extra / year) if year > 0.5 and extra > 0 else None,
                    "breaks": [text for k, text in broken_rules(data, new, r.exposed).items() if k not in already],
                    "mostFrom": most_from([base[d.ticket.id] - d.lost for d in r.tickets], saved),
                    "oneTicket": {"id": top.ticket.id, "what": top.ticket.what, "saved": round(gain, 1)}
                    if saved > 0 and gain >= ONE_TICKET * saved else None,
                    "overBudget": cost(data, new) > plan.budget})
    useful = [s for s in out if s["saved"] >= 1]
    return sorted(useful, key=lambda s: (bool(s["breaks"]), s["overBudget"], bool(s["oneTicket"]),
                                         s["cost"] / s["saved"], -s["saved"]))


def price_of_rules(data: Data, plan: Plan) -> dict:
    """What each rule costs in lost hours: the same log with the rule and without it."""
    held = _with(plan, {"vendor_donor": False})
    let = _with(plan, {"vendor_donor": True})
    strict = _with(plan, {"approval": "all"})
    narrow = _with(plan, {"approval": "donor"})
    r = replay(data, let)
    apps = [t for t in data.tickets if t.kind == "new app"]
    return {"donorHours": round(total(replay(data, held)) - total(r), 1), "donorTickets": len(r.exposed),
            "outside": plan.desk or plan.after == "vendor",
            "approvalHours": round(total(replay(data, strict)) - total(replay(data, narrow)), 1),
            "apps": len(apps), "donorApps": sum(t.donor for t in apps)}
