"""Where should a field technician's seat go? Prices every office as an answer and lets the rules refuse some of them."""
from collections.abc import Callable
from functools import lru_cache

from . import geo
from .demand import SHIP_DESK_HOURS, Need, needs
from .model import Office, Scenario
from .tickets import Log, parse_tickets

EPS = 1e-6
Miles = Callable[[Office, Office], float]
Choices = dict[str, tuple[float, dict[str, tuple[float, float]]]]


def assign(choices: Choices, room: dict[str, float]) -> dict[str, str | None]:
    """Cheapest cover: each office goes to one hub or to the partner (None) and no hub passes its free hours.

    choices: office -> (partner cost a week, {hub: (hours a week, mileage cost a week)})
    """
    pairs = [(o, h, hours, cost - partner) for o, (partner, hubs) in choices.items()
             for h, (hours, cost) in hubs.items() if hours <= room[h] + EPS and cost < partner]
    cover: dict[str, str | None] = dict.fromkeys(choices)
    if not pairs:
        return cover
    # Imported here so that /health answers before the solver library is loaded.
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp

    offices, hubs = sorted({p[0] for p in pairs}), sorted({p[1] for p in pairs})
    a = np.zeros((len(offices) + len(hubs), len(pairs)))
    for i, (o, h, hours, _) in enumerate(pairs):
        a[offices.index(o), i] = 1
        a[len(offices) + hubs.index(h), i] = hours
    limit = [1.0] * len(offices) + [room[h] for h in hubs]
    res = milp([p[3] for p in pairs], integrality=np.ones(len(pairs)), bounds=Bounds(0, 1),
               constraints=LinearConstraint(a, -np.inf, limit), options={"mip_rel_gap": 0, "time_limit": 5})
    if res.status != 0:
        raise RuntimeError("The cover plan did not solve in time; use fewer offices")
    for (o, h, _, _), x in zip(pairs, res.x, strict=True):
        if x > 0.5:
            cover[o] = h
    return cover


def money(x: float) -> str:
    return f"${x:,.0f}"


def change(what: str, x: float) -> str:
    return f"{what} stays the same" if round(x) == 0 else f"{what} {'falls' if x > 0 else 'rises'} by {money(abs(x))}"


def working_time(option: dict) -> float:
    """Priced hours and lost days. They matter, but no invoice shows them."""
    return option["cost"]["desk"] + option["cost"]["lost"]


def listing(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def city_matters(pick: dict, ref: dict) -> bool:
    """Near-equal cities are only worth naming when the advice is to put a seat somewhere new."""
    return pick is not ref and pick["city"] is not None


class Planner:
    def __init__(self, s: Scenario, log: Log, miles: Miles = geo.miles):
        self.s, self.r, self.log, self.miles = s, s.rules, log, miles
        self.office = {o.office: o for o in s.offices}
        self.needs = needs(s, log)
        self.leaver = next((t for t in s.team if t.seat == s.leaver), None)
        self.base = [t for t in s.team if t.seat != s.leaver]
        hours = sorted(t.hours for t in s.team)
        self.new_hours = self.leaver.hours if self.leaver else hours[len(hours) // 2] if hours else 28

    def partner_cost(self, n: Need) -> dict[str, float]:
        late = max(0, self.r.partner_days - self.r.stopped_days)
        return {"partner": n.partner_visits * self.r.callout + max(0, n.hands - n.partner_visits) * self.r.partner_hour,
                "lost": n.stopped * late * self.r.lost_day}

    def option(self, city: str | None) -> dict:
        r, team = self.r, {}
        for t in self.base:
            team.setdefault(t.home, []).append(t.hours)
        if city:
            team.setdefault(city, []).append(self.new_hours)

        kept = 1 - r.walkups_to_desk / 100
        own = {h: self.needs[h].hands + kept * self.needs[h].walkups_if_seated for h in team}
        cap = {h: sum(v) * r.load / 100 for h, v in team.items()}
        room = {h: max(0.0, cap[h] - own[h]) for h in team}

        choices: Choices = {}
        drive: dict[tuple[str, str], tuple[float, float, float]] = {}
        for o, n in self.needs.items():
            if o in team or n.hands <= EPS:
                continue
            hubs = {}
            for h in team:
                m = self.miles(self.office[o], self.office[h])
                one_way = m / geo.MPH
                hours = n.hands + n.visits * 2 * one_way
                drive[o, h] = (one_way, hours, n.visits * 2 * m * r.mile_cost)
                if one_way <= r.max_drive + EPS:
                    hubs[h] = drive[o, h][1:]
            choices[o] = (sum(self.partner_cost(n).values()), hubs)
        cover = assign(choices, room)

        used = {h: own[h] + sum(drive[o, h][1] for o, c in cover.items() if c == h) for h in team}
        moved = sum(n.walkups * (r.walkups_to_desk / 100 if o in team else 1) for o, n in self.needs.items())
        ships = sum(n.ships for n in self.needs.values())
        desk = moved + ships * SHIP_DESK_HOURS
        weekly = {"mileage": sum(drive[o, h][2] for o, h in cover.items() if h), "partner": 0.0, "lost": 0.0,
                  "desk": desk * r.desk_hour, "ship": ships * r.ship_cost}
        for o, h in cover.items():
            if h is None:
                for k, v in self.partner_cost(self.needs[o]).items():
                    weekly[k] += v

        short = {h: own[h] - cap[h] for h in team if own[h] > cap[h] + EPS}
        desk_over = max(0.0, desk - r.desk_spare)
        desk_over = desk_over if desk_over > EPS else 0.0
        fails = [f"{h} needs {own[h]:.1f} h a week for its own office and has {cap[h]:.1f} h" for h in short]
        if desk_over:
            fails.append(f"the help desk would take on {desk:.1f} h a week and has {r.desk_spare:.1f} h spare, "
                         f"{desk_over:.1f} h too few")
        seats = len(self.base) + (city is not None)
        cost = {"seats": seats * r.seat_cost, **{k: v * 52 for k, v in weekly.items()}}
        late = sum(self.needs[o].stopped for o, h in cover.items() if h is None) * (r.partner_days > r.stopped_days)
        return {
            "city": city, "seats": seats, "yearly": sum(cost.values()), "cost": cost, "weekly": sum(weekly.values()),
            "desk": desk, "short": sum(short.values()), "desk_over": desk_over, "fails": fails, "late_quarter": late * 13,
            "hubs": [{"city": h, "seats": len(team[h]), "used": used[h], "cap": cap[h], "hours": sum(team[h]),
                      "own": own[h]} for h in sorted(team)],
            "offices": [self.row(o, team, cover, drive, cap, used) for o in self.needs],
        }

    def row(self, o: str, team: dict, cover: dict, drive: dict, cap: dict, used: dict) -> dict:
        n, r = self.needs[o], self.r
        if o in team:
            return {"office": o, "how": "resident", "from": o, "drive": 0, "why": "A technician sits here."}
        if o not in cover:
            return {"office": o, "how": "none", "from": None, "drive": 0,
                    "why": "No ticket here needed hands in this export."}
        partner = sum(self.partner_cost(n).values())
        if h := cover[o]:
            one_way, hours, cost = drive[o, h]
            return {"office": o, "how": "drive", "from": h, "drive": one_way,
                    "why": f"{h} is a {one_way:.1f} h drive. {n.visits:.1f} visits a week take {hours:.1f} h and "
                           f"{money(cost)} in mileage. The partner would cost {money(partner)} a week, "
                           "late tickets included."}
        near = sorted((drive[o, h][0], h) for h in team)
        if not near:
            why = "No technician is left to drive here."
        elif near[0][0] > r.max_drive + EPS:
            why = f"The nearest technician, in {near[0][1]}, is a {near[0][0]:.1f} h drive; the limit is {r.max_drive} h."
        else:
            parts = []
            for one_way, h in near:
                if one_way > r.max_drive + EPS:
                    break
                _, hours, cost = drive[o, h]
                if cost >= partner:
                    parts.append(f"driving from {h} costs {money(cost)} a week, no less than the partner")
                else:
                    parts.append(f"{h} would need {hours:.1f} h a week and has {max(0, cap[h] - used[h]):.1f} h left")
            why = listing(parts) + "."
            why = why[0].upper() + why[1:]
        return {"office": o, "how": "partner", "from": None, "drive": near[0][0] if near else 0,
                "why": f"{why} The partner costs {money(partner)} a week, late tickets included."}

    def options(self) -> list[dict]:
        return [self.option(c) for c in [None, *self.office]]

    def advise(self, options: list[dict]) -> dict:
        r = self.r
        home = self.leaver.home if self.leaver else None
        ref = next(o for o in options if o["city"] == home)
        order = sorted(options, key=lambda o: (o["yearly"], o["city"] or ""))
        passing = [o for o in order if not o["fails"]]
        if passing:
            pick = passing[0]
            kept = not ref["fails"] and ref["yearly"] - pick["yearly"] < r.min_saving - EPS
            near = pick if kept and pick is not ref else None
            pick = ref if kept else pick
        else:
            pick, near = min(order, key=lambda o: (round(o["short"] + o["desk_over"], 6), o["yearly"])), None
        equal = [o["city"] for o in passing if o is not pick and o["city"]
                 and o["yearly"] - pick["yearly"] < r.min_saving - EPS] if city_matters(pick, ref) else []
        blocked = next((o for o in order if o["fails"] and pick["yearly"] - o["yearly"] >= r.min_saving), None)

        city = pick["city"]
        if self.leaver:
            kind = "close" if city is None else "refill" if city == home else "move"
            title = {"close": f"Do not refill the {home} seat", "refill": f"Refill the seat in {home}",
                     "move": f"Move the {home} seat to {city}"}[kind]
        else:
            kind = "none" if city is None else "add"
            title = "Do not add a seat" if city is None else f"Add a seat in {city}"
        if not passing:
            title = f"No option passes. Least bad: {title[0].lower()}{title[1:]}"
        return {"kind": kind, "city": city, "title": title, "passes": bool(passing), "reference": home,
                "saving": ref["yearly"] - pick["yearly"], "reasons": self.reasons(pick, ref, near, equal),
                "equal": equal,
                "blocked": blocked and {"city": blocked["city"], "saving": pick["yearly"] - blocked["yearly"],
                                        "why": "; ".join(blocked["fails"])},
                "todo": self.todo(pick) if not passing else []}

    def reasons(self, pick: dict, ref: dict, near: dict | None, equal: list[str]) -> list[str]:
        out, home = [], self.leaver.home if self.leaver else None
        if (weeks := self.log.weeks) < 4:
            out.append(f"This rests on only {weeks} {'week' if weeks == 1 else 'weeks'} of tickets. "
                       "A longer export gives safer advice.")
        if home and (n := self.needs[home]).onsite:
            rank = sorted((-m.onsite, o) for o, m in self.needs.items()).index((-n.onsite, home)) + 1
            out.append(f"{home} is number {rank} of {len(self.needs)} by on-site tickets, but {n.walkup_tickets} of its "
                       f"{n.onsite} were help desk work that a technician did in person. It needs hands for {n.hands:.1f} h a week.")
        if pick is not ref:
            total = ref["yearly"] - pick["yearly"]
            paid = round(total - working_time(ref) + working_time(pick))
            time = round(total) - paid  # the two printed amounts add up to the printed saving
            out.append(f"{change('Money paid out', paid)} a year. "
                       f"{change('Working time (help desk hours and lost days)', time)}.")
            before, after = self.reached(ref), self.reached(pick)
            if won := [o for o in after if o not in before]:
                out.append(f"{listing(won)} would have a technician in reach instead of the partner.")
            if lost := [o for o in before if o not in after]:
                out.append(f"{listing(lost)} would go to the partner.")
            a, b = ref["late_quarter"], pick["late_quarter"]
            if abs(a - b) >= 0.5:
                out.append(f"Tickets that stop someone from working and miss the target: {b:.0f} a quarter instead of {a:.0f}.")
        if near:
            where = f"A seat in {near['city']}" if near["city"] else "Having no seat"
            out.append(f"{where} is only {money(ref['yearly'] - near['yearly'])} a year cheaper, under your "
                       f"{money(self.r.min_saving)} threshold for a change.")
        if equal:
            out.append(f"{listing(equal)} cost nearly the same, within your {money(self.r.min_saving)} threshold. "
                       "Choose by what holds when an assumption changes, then by who applies.")
        return out

    def reached(self, option: dict) -> list[str]:
        return [o["office"] for o in option["offices"] if o["how"] in ("resident", "drive")]

    def todo(self, pick: dict) -> list[str]:
        out = []
        if pick["desk_over"]:
            out.append(f"Free {pick['desk_over']:.1f} h a week at the help desk, or leave more walk-ups with technicians.")
        for h in pick["hubs"]:
            if h["own"] > h["cap"] + EPS:
                out.append(f"Take {h['own'] - h['cap']:.1f} h a week of work out of {h['city']}: "
                           "ship what can be shipped, or send walk-ups to the help desk.")
        return out

    def note(self, options: list[dict], advice: dict) -> str:
        r, by = self.r, {o["city"]: o for o in options}
        pick, ref, gap = by[advice["city"]], by[advice["reference"]], by[None]
        total = sum(n.onsite for n in self.needs.values())
        lines = [f"DECISION: {advice['title']}.", "",
                 (f"Basis: {total:,} on-site tickets, {self.log.first} to {self.log.last} "
                  f"({self.log.weeks} weeks), {len(self.needs)} offices."),
                 (f"Yearly cost of field cover: {money(pick['yearly'])}, of which {money(pick['yearly'] - working_time(pick))} "
                  f"is paid out and {money(working_time(pick))} is working time (help desk hours and lost days).")]
        if pick is not ref:
            other = f"refilling in {ref['city']}" if ref["city"] else "adding no seat"
            word = "less" if advice["saving"] >= 0 else "more"
            lines.append(f"That is {money(abs(advice['saving']))} {word} than {other}.")
        lines += ["", "Why:", *[f"- {x}" for x in advice["reasons"]]]
        if advice["blocked"]:
            b = advice["blocked"]
            name = f"A seat in {b['city']}" if b["city"] else "No seat"
            lines.append(f"- {name} would be {money(b['saving'])} cheaper but is refused: {b['why']}.")
        lines += [f"- {x}" for x in advice["todo"]]
        lines += ["", "Cover by technician city:"]
        for h in pick["hubs"]:
            far = [o["office"] for o in pick["offices"] if o["how"] == "drive" and o["from"] == h["city"]]
            lines.append(f"- {h['city']} ({h['seats']}): {', '.join(far) or 'own office only'}. "
                         f"{h['used']:.1f} of {h['cap']:.1f} h a week.")
        if far := [o["office"] for o in pick["offices"] if o["how"] == "partner"]:
            lines.append(f"- Partner: {', '.join(far)}.")
        lines.append(f"- Help desk: takes on {pick['desk']:.1f} of {r.desk_spare:.1f} spare h a week.")
        if pick["city"] and self.leaver and r.gap_weeks:
            far = [o["office"] for o in gap["offices"] if o["how"] == "partner"]
            lines += ["", (f"Until the hire starts ({r.gap_weeks} weeks): partner covers {', '.join(far) or 'nobody'}. "
                           f"Running cost {money(gap['weekly'])} a week.")]
            lines += [f"- Not covered yet: {f}." for f in gap["fails"]]
        return "\n".join(lines)


@lru_cache(maxsize=1)
def sample_log() -> Log:
    from .sample import OFFICES, tickets_csv
    return parse_tickets(tickets_csv(), OFFICES)


def read_log(s: Scenario) -> Log:
    from .sample import OFFICES
    if s.tickets_csv is None and s.offices == OFFICES:
        return sample_log()
    from .sample import tickets_csv
    log = parse_tickets(tickets_csv() if s.tickets_csv is None else s.tickets_csv, s.offices)
    if not log.tickets:
        raise ValueError("no usable on-site ticket in this export")
    return log


def decide(s: Scenario, miles: Miles = geo.miles) -> dict:
    log = read_log(s)
    p = Planner(s, log, miles)
    options = p.options()
    advice = p.advise(options)
    return {"advice": advice, "options": options, "note": p.note(options, advice),
            "needs": [vars(n) for n in p.needs.values()],
            "log": {"tickets": len(log.tickets), "rejected": log.rejected[:20], "rejected_count": len(log.rejected),
                    "remote": log.remote, "filled": log.filled, "unknown": log.unknown, "weeks": log.weeks,
                    "first": log.first, "last": log.last}}


def stress(s: Scenario, miles: Miles = geo.miles) -> dict:
    """The same decision with one assumption changed at a time."""
    log, r = read_log(s), s.rules
    cases = [
        ("Tickets grow 20%", {"growth": min(300, (100 + r.growth) * 1.2 - 100)}),
        ("Tickets fall 20%", {"growth": max(-90, (100 + r.growth) * 0.8 - 100)}),
        ("Help desk has half the spare hours", {"desk_spare": r.desk_spare / 2}),
        ("Partner arrives on target", {"partner_days": r.stopped_days}),
        ("Partner charges 25% more", {"callout": min(10_000, r.callout * 1.25),
                                      "partner_hour": min(5_000, r.partner_hour * 1.25)}),
        ("A lost working day costs half", {"lost_day": r.lost_day / 2}),
        ("Technicians may drive one hour less", {"max_drive": max(0, r.max_drive - 1)}),
    ]
    base = Planner(s, log, miles)
    now = base.advise(base.options())
    contenders = list(dict.fromkeys([now["city"], *now["equal"][:3], now["reference"], None]))
    out = []
    for name, change in cases:
        p = Planner(s.model_copy(update={"rules": r.model_copy(update=change)}), log, miles)
        options = {o["city"]: o for o in p.options()}
        passing = [o["yearly"] for o in options.values() if not o["fails"]]
        out.append({"case": name, "title": p.advise(list(options.values()))["title"], "results": [
            {"holds": not options[c]["fails"] and options[c]["yearly"] - min(passing) < r.min_saving - EPS,
             "fails": bool(options[c]["fails"]), "gap": options[c]["yearly"] - min(passing) if passing else None}
            for c in contenders]})
    score = [sum(c["results"][i]["holds"] for c in out) for i in range(len(contenders))]
    return {"contenders": contenders, "score": score, "cases": out}
