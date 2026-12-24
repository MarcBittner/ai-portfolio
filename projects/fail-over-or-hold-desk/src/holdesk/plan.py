"""Chooses, for each service, between staying put and moving some or all users, to lose the fewest user-minutes.

For a service with N users of whom a share f fails, a repair R minutes away, a cutover at minute S, a DNS delay D,
a sign-in rate r and M users moved (g is the share that would still fail through a service it needs):

    stay:  N f R
    move:  N f S  +  M D + M^2 / 2r  +  ((N - M) f + M g) (R - S)

The queue term grows with the square of M, so the last user worth moving is M = r ((f - g)(R - S) - D).
"""

from dataclasses import asdict, dataclass
from datetime import timedelta
from functools import cache
from math import ceil, floor

from .checks import Check, Fix, Limit, check, options
from .conf import Conf, ConfError, parse
from .models import Scenario, Service

OUTLOOK = (15, 30, 60, 90, 120, 180, 240)


@dataclass
class Pick:
    service: Service
    moved: int
    cutover: int
    lost: float
    through: float  # g: share of moved users who still fail through a needed service
    fixes: list[dict]
    limit: Limit | None = None
    room: int = 0


def read_configs(s: Scenario) -> tuple[Conf, Conf]:
    out = []
    for name, text in ((s.east_name, s.east_conf), (s.west_name, s.west_conf)):
        try:
            out.append(parse(text))
        except ConfError as e:
            raise ValueError(f"{name} configuration, {e}") from e
    return out[0], out[1]


def in_order(services: list[Service]) -> list[Service]:
    """Needed services first."""
    known = {s.id: s for s in services}
    if len(known) != len(services):
        raise ValueError("Two services have the same id")
    for s in services:
        for n in s.needs:
            if n not in known:
                raise ValueError(f"{s.label} needs '{n}', which is not in the list of services")
    out: list[Service] = []
    while len(out) < len(services):
        ready = [s for s in services if s not in out and all(known[n] in out for n in s.needs)]
        if not ready:
            raise ValueError("Services need each other in a circle")
        out += ready
    return out


def move_cost(s: Service, moved: int, cutover: float, through: float, repair: float, dns: float) -> float:
    f, r = s.failing_pct / 100, s.signins_per_min
    after = (s.east_users - moved) * f + moved * through
    return s.east_users * f * cutover + moved * dns + moved * moved / (2 * r) + after * (repair - cutover)


def worth_moving(s: Service, cutover: float, through: float, repair: float, dns: float) -> int:
    """How many users can queue before the last one waits longer than staying would cost."""
    gain = (s.failing_pct / 100 - through) * (repair - cutover) - dns
    return max(0, floor(s.signins_per_min * gain + 1e-9)) if repair > cutover else 0


def _place(fixes: list[Fix], free: tuple[int, ...], approval: int) -> tuple[list[dict], tuple[int, ...], int]:
    """Hands each fix to the engineer who is free first."""
    clock, done, ready = list(free), [], approval
    for f in sorted(fixes, key=lambda f: -f.minutes):
        who = clock.index(min(clock))
        start, clock[who] = clock[who], clock[who] + f.minutes
        ready = max(ready, clock[who])
        done.append({"id": f.id, "engineer": who + 1, "start": start, "end": clock[who]})
    return done, tuple(clock), ready


class Planner:
    def __init__(self, scenario: Scenario):
        self.s = scenario
        self.east, self.west = read_configs(scenario)
        self.services = in_order(scenario.services)
        virtuals = [x.virtual for x in self.services]
        self._east = self.east.only(virtuals)
        self._west = self.west.only(virtuals, {o.name for o in self._east.objects.values()} | self._east.words())
        self._options: dict = {}

    def checks(self, repair: int) -> dict[str, Check]:
        s = self.s
        return {
            x.id: check(x, self._east, self._west, s.now, repair, s.fix_minutes, (s.east_name, s.west_name))
            for x in self.services
        }

    def options(self, service: Service, result: Check):
        key = (service.id, bool(result.unfixable), tuple(f.id for f in result.fixes))
        if key not in self._options:
            self._options[key] = options(service, result, self._east, self._west)
        return self._options[key]

    def solve(self, repair: int, checks: dict[str, Check]) -> dict[str, Pick]:
        s = self.s
        choices = {
            x.id: [] if x.pinned or not x.east_users else self.options(x, checks[x.id]) for x in self.services
        }
        by_id = {x.id: x for x in self.services}

        @cache
        def best(left: frozenset, free: tuple[int, ...], known: tuple):
            """Lowest loss for the services still open, whoever goes first."""
            if not left:
                return 0.0, None
            decided = {name: (share, start) for name, share, start in known}
            top = (float("inf"), None)
            for name in sorted(left):
                x = by_id[name]
                if any(n in left for n in x.needs):
                    continue
                rest = left - {name}
                wanted = {n for other in rest for n in by_id[other].needs}

                def go(share, start, free, pick, rest=rest, wanted=wanted, name=name):
                    nonlocal top
                    after = tuple(sorted((n, *v) for n, v in {**decided, name: (share, start)}.items() if n in wanted))
                    cost, tail = best(rest, tuple(sorted(free)), after)
                    if pick.lost + cost < top[0] - 1e-9:
                        top = (pick.lost + cost, (pick, tail))

                f = x.failing_pct / 100
                hold = x.east_users * f * repair
                share = f if x.east_users else 0.0
                go(share, 0, free, Pick(x, 0, 0, hold, 0, []))
                through = max([decided[n][0] for n in x.needs], default=0.0)
                for fixes, space, limit in choices[name]:
                    placed, clock, ready = _place(fixes, free, s.approval)
                    cut = max([ready, *(decided[n][1] for n in x.needs)])
                    moved = min(x.east_users, space, worth_moving(x, cut, through, repair, s.dns))
                    if moved <= 0:
                        continue
                    lost = move_cost(x, moved, cut, through, repair, s.dns)
                    if hold - lost < hold * s.min_saving_pct / 100:
                        continue
                    share = f * (x.east_users - moved) / (x.east_users + x.west_users)
                    go(share, cut, clock, Pick(x, moved, cut, lost, through, placed, limit, space))
            return top

        _, chain = best(frozenset(by_id), (s.approval,) * s.engineers, ())
        picks: dict[str, Pick] = {}
        clock = [s.approval] * s.engineers
        while chain:
            pick, chain = chain
            # The search only knew when somebody is free. Here the fixes get a person.
            for step in pick.fixes:
                who = clock.index(step["start"])
                clock[who] = step["end"]
                step["engineer"] = who + 1
            picks[pick.service.id] = pick
        return picks

    def blind(self, repair: int, checks: dict[str, Check]) -> dict:
        """What happens when every service is moved at once, as the standby stands."""
        s, cut = self.s, min(self.s.approval, repair)
        lost, out, reasons, open_waf = 0.0, 0.0, [], []
        broken: dict[str, str] = {}
        for x in self.services:
            f, n, c = x.failing_pct / 100, x.east_users, checks[x.id]
            why = next((k.title for k in c.findings if k.stops and k.kind != "waf"), None)
            why = why or next((f"Needs {self.label(k)}, which is broken there" for k in x.needs if k in broken), None)
            if why:
                broken[x.id] = why
                lost += n * f * cut + n * (repair - cut)
                out += n
                if n:
                    reasons.append(f"{x.label}: all {n:,} users out. {why}.")
                continue
            fits = min(n, c.room)
            lost += n * f * cut + fits * s.dns + fits * fits / (2 * x.signins_per_min) + (n - fits) * (repair - cut)
            out += n - fits
            if fits < n:
                first = c.limits[0].label.lower()
                reasons.append(f"{x.label}: {n - fits:,} of {n:,} users do not fit. First limit: {first}.")
            if any(k.stops and k.kind == "waf" for k in c.findings) and n:
                open_waf.append(x.label)
        if open_waf:
            reasons.append(f"{', '.join(open_waf)}: runs without a WAF that is known to block.")
        return {"lost": round(lost), "without_service": round(out), "reasons": reasons}

    def label(self, service_id: str) -> str:
        return next(x.label for x in self.services if x.id == service_id)

    def clock(self, minute: float) -> str:
        return (self.s.now + timedelta(minutes=minute)).strftime("%H:%M")

    # --- what the screen shows ---

    def describe(self, pick: Pick, c: Check, repair: int) -> dict:
        s, x = self.s, pick.service
        f, hold = x.failing_pct / 100, x.east_users * x.failing_pct / 100 * repair
        left = x.east_users - pick.moved
        out = {
            "id": x.id, "label": x.label, "virtual": x.virtual, "users": x.east_users, "failing_pct": x.failing_pct,
            "moved": pick.moved, "left": left, "cutover": pick.cutover, "lost": round(pick.lost),
            "hold_lost": round(hold), "limited_by": None, "break_even": None, "schedule": pick.fixes,
            "queue_end": None, "back_at": repair if left and f else None, "sla_in": x.sla_minutes - s.elapsed,
            "without_service": round(left * f + pick.moved * pick.through), "room": c.room,
            "findings": [asdict(k) for k in c.findings], "limits": [asdict(k) for k in c.limits],
            "fixes": [{k: v for k, v in asdict(k).items() if k != "data"} for k in c.fixes],
        }
        if not x.east_users:
            return out | {"decision": "done", "reason": f"No users left at {s.east_name}."}
        if not pick.moved:
            return out | {"decision": "hold", "reason": self.why_hold(x, c, repair)}

        r = x.signins_per_min
        out["queue_end"] = round(pick.cutover + s.dns + pick.moved / r, 1)
        out["back_at"] = max(out["queue_end"], repair if out["without_service"] else 0)
        if f > pick.through:
            even = pick.cutover + (s.dns + pick.moved / (2 * r)) / (f - pick.through)
            out["break_even"] = ceil(even - 1e-9)
        if not left:
            why = f"All {pick.moved:,} fit, and the last one is signed in by {self.clock(out['queue_end'])}."
            if any(not k.required and k.id in {p["id"] for p in pick.fixes} for k in c.fixes):
                why = f"Only {c.room:,} fit today. With the extra room added first, all {pick.moved:,} can go."
            return out | {"decision": "move_all", "reason": why}
        if pick.moved == pick.room:
            out["limited_by"] = pick.limit.kind
            why = (f"{pick.moved:,} fit. {pick.limit.label} is the limit: {pick.limit.detail}."
                   f" The other {left:,} stay at {s.east_name}.")
        else:
            out["limited_by"] = "queue"
            why = (f"{r:,} sign-ins a minute is the limit. User number {pick.moved + 1:,} would wait in the queue"
                   f" longer than staying costs. The other {left:,} stay at {s.east_name}.")
        return out | {"decision": "move_part", "reason": why}

    def why_hold(self, x: Service, c: Check, repair: int) -> str:
        s, f = self.s, x.failing_pct / 100
        if not f:
            return "Nobody is failing."
        if x.pinned:
            return f"Kept at {s.east_name} by you."
        if c.unfixable:
            return f"Cannot move in this incident. {c.unfixable[0]}."
        choices = self.options(x, c)
        if not choices:
            return f"No room at {s.west_name}, and no fix that adds any."
        each = f * repair
        if each <= s.dns:
            return (f"A move cuts every user off for about {s.dns} minutes. Staying costs {each:.1f} minutes a user"
                    " on average.")
        best = 0.0
        for fixes, space, _ in choices:
            cut = _place(fixes, (s.approval,) * s.engineers, s.approval)[2]
            m = min(x.east_users, space, worth_moving(x, cut, 0, repair, s.dns))
            if m:
                best = max(best, 1 - move_cost(x, m, cut, 0, repair, s.dns) / (x.east_users * each))
        if best * 100 >= s.min_saving_pct and best > 0:
            if x.needs:
                needs = " and ".join(self.label(n) for n in x.needs)
                return f"It needs {needs}, and moving without it gains too little."
            return "The engineers are worth more on the other services first."
        if best <= 0:
            return "By the time a move has paid for itself, the repair is done."
        return f"The best move saves {best * 100:.0f}% of the lost time, below your {s.min_saving_pct}% bar for the risk."


def assess(scenario: Scenario) -> dict:
    p = Planner(scenario)
    repair = scenario.repair
    checks = p.checks(repair)
    picks = p.solve(repair, checks)
    shown = [p.describe(picks[x.id], checks[x.id], repair) for x in scenario.services]
    hold = sum(x["hold_lost"] for x in shown)

    outlook = []
    for r in sorted({*OUTLOOK, repair}):
        there = p.checks(r) if r != repair else checks
        at = p.solve(r, there) if r != repair else picks
        outlook.append({"repair": r, "moved": {k: v.moved for k, v in at.items()}})
    return {
        "services": shown,
        "plans": {
            "hold": {"lost": hold, "without_service": round(sum(x["users"] * x["failing_pct"] / 100 for x in shown))},
            "blind": p.blind(repair, checks),
            "advice": {"lost": round(sum(k.lost for k in picks.values())),
                       "without_service": sum(x["without_service"] for x in shown)},
        },
        "outlook": outlook,
        "headline": _headline(scenario, shown),
    }


def _headline(s: Scenario, shown: list[dict]) -> str:
    going = sorted((x for x in shown if x["moved"]), key=lambda x: x["cutover"])
    done = [x["label"] for x in shown if x["decision"] == "done"]
    if not going and done:
        rest = _join([x["label"] for x in shown if x["decision"] == "hold"] or ["nothing"])
        return f"No further move. {_join(done)} no longer run at {s.east_name}. Hold {rest} there until the repair."
    if not going:
        return f"Hold. Keep every service at {s.east_name} and repair it there."
    staying = [x["label"] for x in shown if x["decision"] == "hold"]
    text = f"Move {_join([x['label'] for x in going])} to {s.west_name}."
    if staying:
        text += f" Hold {_join(staying)}."
    first = min((f for x in going for f in x["schedule"]), key=lambda f: (f["start"], f["engineer"]), default=None)
    if first:
        n = len({f["id"] for x in going for f in x["schedule"]})
        text += f" Do {n} fix{'es' if n > 1 else ''} at {s.west_name} first."
    return text


def _join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
