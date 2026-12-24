"""The gate and the people, settled together: what the log proves, and what two hubs can staff in one quarter."""
import math
from dataclasses import dataclass, field

from .models import HUBS, SKILLS, WEEKS, Bet, Review, Rules
from .table import Usage, read_log

Z = 1.645  # 90% interval, 5% on each side
FIX_WEEKS = {"people": 2, "owner": 1, "gateway": 2, "standards": 1}
GOES = ("transfer", "scale")
EPS = 1e-9


def interval(kept: float, cases: float) -> tuple[float, float]:
    """Wilson score interval of a share."""
    if cases <= 0:
        return 0, 1
    p, zz = kept / cases, Z * Z / cases
    mid, half = p + zz / 2, Z * math.sqrt(p * (1 - p) / cases + zz / (4 * cases))
    return max(0, (mid - half) / (1 + zz)), min(1, (mid + half) / (1 + zz))


def required(kept: int, cases: int, more: int, bar: float) -> int | None:
    """How many of `more` new cases must be kept for the low end to reach the bar; None if even all are too few."""
    if more <= 0 or interval(kept + more, cases + more)[0] < bar:
        return None
    lo, hi = 0, more
    while lo < hi:
        mid = (lo + hi) // 2
        if interval(kept + mid, cases + more)[0] >= bar:
            hi = mid
        else:
            lo = mid + 1
    return lo


@dataclass
class BetResult:
    id: str
    kept: int
    cases: int
    squad_cases: int
    squad_kept: int
    rate: float
    low: float
    high: float
    evidence: str  # proven, missed, open
    people: int
    people_needed: int
    top_share: float
    gateway_share: float
    seen_cost: float
    cost_per_case: float
    net: float
    best_net: float
    cases_per_week: float
    extension_cases: int
    extension_needed: int | None
    extension_likely: int
    open_points: list[str]
    advice: str  # stop, continue, go
    reason: str
    weeks: int
    decision: str = ""  # stop, continue, pause, wait, transfer, scale
    overruled: bool = False
    refused: str | None = None
    short: list[dict] = field(default_factory=list)


def evidence_weeks(kept: int, cases: int, per_week: float, bar: float, limit: int) -> int | None:
    """Weeks until more cases can settle it: at the present rate, else at the best rate the log still allows."""
    if not cases:
        return None
    for w in range(1, limit + 1):
        m = math.floor(per_week * w + EPS)
        need = required(kept, cases, m, bar)
        if need is not None and need * cases <= kept * m:
            return w
    m = math.floor(per_week * limit + EPS)
    need = required(kept, cases, m, bar)
    return limit if need is not None and need <= math.floor(interval(kept, cases)[1] * m) else None


def judge(b: Bet, u: Usage, last_week: int, rules: Rules) -> BetResult:
    cases, bar, limit = sum(u.outside.values()), b.bar / 100, rules.extension_weeks
    low, high = interval(u.kept, cases)
    evidence = "proven" if low >= bar else "missed" if high < bar else "open"
    window = min(4, last_week)
    per_week = sum(n for w, n in u.by_week.items() if w > last_week - window) / window
    everything = cases + u.squad_cases
    cost = max(b.invoice, u.seen_cost) / everything if everything else 0
    more = math.floor(per_week * limit + EPS)
    need_people = rules.min_people if b.stage == "labs" else math.ceil(b.invited / 2)
    top = max(u.outside.values()) / cases if cases else 0
    r = BetResult(
        id=b.id, kept=u.kept, cases=cases, squad_cases=u.squad_cases, squad_kept=u.squad_kept,
        rate=u.kept / cases if cases else 0, low=low, high=high, evidence=evidence,
        people=len(u.active), people_needed=need_people, top_share=top,
        gateway_share=min(1, u.seen_cost / b.invoice) if b.invoice else 1, seen_cost=u.seen_cost, cost_per_case=cost,
        net=b.cases_per_year * (low * b.value_per_case - cost), best_net=b.cases_per_year * (high * b.value_per_case - cost),
        cases_per_week=per_week, extension_cases=more, extension_needed=required(u.kept, cases, more, bar),
        extension_likely=math.floor(high * more), open_points=[], advice="stop", reason="", weeks=0)

    learn = None
    if evidence == "open":
        r.open_points.append("evidence")
        learn = evidence_weeks(u.kept, cases, per_week, bar, limit)
    narrow = r.people < need_people or top > rules.top_share_pct / 100
    if narrow:
        r.open_points.append("people")
    if not b.owner:
        r.open_points.append("owner")
    if r.gateway_share < rules.gateway_pct / 100:
        r.open_points.append("gateway")
    if b.missing:
        r.open_points.append("standards")

    if not cases:
        r.reason = "nobody"
    elif evidence == "missed":
        r.reason = "missed"
    elif r.best_net <= 0 or (evidence == "proven" and r.net <= 0):
        r.reason = "loses_money"
    elif (evidence == "open" or narrow) and b.extension_used:
        r.reason = "extension_used"
    elif evidence == "open" and learn is None:
        r.reason = "cannot_settle"
    elif r.open_points:
        repair = FIX_WEEKS["gateway"] * ("gateway" in r.open_points) + FIX_WEEKS["standards"] * len(set(b.missing))
        r.advice, r.reason = "continue", "open"
        r.weeks = max(learn or 0, min(FIX_WEEKS["people"], limit) if narrow else 0, 0 if b.owner else FIX_WEEKS["owner"], repair)
    else:
        r.advice, r.reason = "go", "passes"
    return r


@dataclass
class Fit:
    short_by_hub: dict[str, float]
    lent: dict[str, float]  # what the lending hub spends, handover included
    at_home: dict[str, float]

    @property
    def short(self) -> float:
        return sum(self.short_by_hub.values())


def fit(have: dict, locked: dict, free: dict, handover: float) -> Fit:
    """Staff one skill: each hub does its own work first, the other lends what is left at the price of the handover."""
    short, lent, home = {}, dict.fromkeys(HUBS, 0.0), {}
    for hub, other in (HUBS, HUBS[::-1]):
        need = locked[hub] + free[hub]
        gap = max(0.0, need - have[hub])
        spare = max(0.0, have[other] - locked[other] - free[other])
        moved = min(gap, free[hub], spare / (1 + handover))
        lent[other] += moved * (1 + handover)
        home[hub] = min(need, have[hub])
        short[hub] = gap - moved if gap - moved > EPS else 0.0
    return Fit(short, lent, home)


class People:
    def __init__(self, q: Review, bench: dict[str, dict[str, int]]):
        self.q, self.bench = q, bench
        self.bets = {b.id: b for b in q.bets}

    def have(self, skill: str, hub: str) -> int:
        return WEEKS * (self.bench[hub][skill] + sum(b.squad[skill] for b in self.q.bets if b.hub == hub))

    def held(self, skill: str, hub: str, holds: dict[str, int]) -> int:
        return sum(self.bets[i].squad[skill] * w for i, w in holds.items() if self.bets[i].hub == hub)

    def fits(self, going, holds) -> dict[str, Fit]:
        out = {}
        for s in SKILLS:
            locked, free = dict.fromkeys(HUBS, 0.0), dict.fromkeys(HUBS, 0.0)
            for i in going:
                b = self.bets[i]
                (locked if b.in_region_only else free)[b.hub] += b.needs[s]
            out[s] = fit({h: self.have(s, h) - self.held(s, h, holds) for h in HUBS}, locked, free,
                         self.q.rules.handover_pct / 100)
        return out

    def ok(self, going, holds) -> bool:
        return all(f.short == 0 for f in self.fits(going, holds).values())


def best_set(who: People, nets: dict[str, float], first: set[str], holds: dict[str, int]) -> list[str]:
    """The staffable set with the most bets that were put first, then the most value. Exact: every branch is tried or bounded."""
    order = sorted(nets, key=lambda i: (i not in first, -nets[i], i))
    best: tuple[tuple, list[str]] = ((0, 0.0), [])

    def walk(at: int, going: list[str], score: tuple):
        nonlocal best
        if score > best[0]:
            best = (score, going)
        rest = order[at:]
        if not rest or (score[0] + sum(i in first for i in rest), score[1] + sum(nets[i] for i in rest)) <= best[0]:
            return
        i = rest[0]
        if who.ok([*going, i], holds):
            walk(at + 1, [*going, i], (score[0] + (i in first), score[1] + nets[i]))
        walk(at + 1, going, score)

    walk(0, [], (0, 0.0))
    return best[1]


@dataclass
class Plan:
    bets: list[BetResult]
    people: list[dict]
    lent: list[dict]
    net: float
    asked: int
    pushed_out: list[str]
    brought_in: list[str]
    net_change: float
    next_hire: dict | None


def _settle(q: Review, results: list[BetResult], calls: dict, bench: dict):
    who, by_id = People(q, bench), {r.id: r for r in results}
    want = {}
    for r in results:
        call = calls.get(r.id)
        want[r.id] = r.advice if call is None or (call == "go" and r.advice != "go") else call
    nets = {i: by_id[i].net for i, w in want.items() if w == "go"}
    first = {i for i in nets if calls.get(i) == "go"}
    forced = {i: q.rules.extension_weeks for i, w in want.items() if w == "continue" and calls.get(i) == "continue"}
    for i in forced:
        if by_id[i].advice == "continue":
            forced[i] = by_id[i].weeks
    going = best_set(who, nets, first, forced)
    holds, paused = dict(forced), []
    learners = [i for i, w in want.items() if w == "continue" and i not in forced]
    for i in sorted(learners, key=lambda i: -by_id[i].best_net):
        if who.ok(going, {**holds, i: by_id[i].weeks}):
            holds[i] = by_id[i].weeks
        else:
            paused.append(i)
    return who, want, going, holds, paused


def plan(q: Review) -> Plan:
    usage, last = read_log(q)
    results = [judge(b, usage[b.id], last, q.rules) for b in q.bets]
    by_id = {r.id: r for r in results}
    calls = {i: c for i, c in q.calls.items() if i in by_id}
    bench = {h: getattr(q.hubs, h) for h in HUBS}
    who, want, going, holds, paused = _settle(q, results, calls, bench)

    for b, r in zip(q.bets, results, strict=True):
        w, call = want[b.id], calls.get(b.id)
        r.overruled = call is not None and call == w and w != r.advice
        if call == "go" and b.id not in going:
            r.refused = "go"
        if w == "stop":
            r.decision, r.weeks = "stop", 0
        elif w == "continue":
            r.decision = "pause" if b.id in paused else "continue"
            r.weeks = holds.get(b.id, r.weeks)
            r.short = _short(who, going, {**holds, b.id: r.weeks}) if b.id in paused else []
        elif b.id in going:
            r.decision = "scale" if b.stage == "product" else "transfer"
        else:
            r.decision, r.short = "wait", _short(who, [*going, b.id], holds)

    before = set(_settle(q, results, {}, bench)[2]) if calls else set(going)
    fits, people, lent = who.fits(going, holds), [], []
    for s in SKILLS:
        for h in HUBS:
            have, held = who.have(s, h), who.held(s, h, holds)
            used, gave = fits[s].at_home[h], fits[s].lent[h]
            people.append({"skill": s, "hub": h, "have": have, "held": held, "used": round(used, 1), "lent": round(gave, 1),
                           "left": round(have - held - used - gave, 1)})
            if gave > EPS:
                lent.append({"skill": s, "from": h, "weeks": round(gave, 1)})

    hires = []
    if any(r.decision == "wait" for r in results):
        for s in SKILLS:
            for h in HUBS:
                more = {k: dict(v) for k, v in bench.items()}
                more[h][s] += 1
                then = _settle(q, results, calls, more)[2]
                gain = sum(by_id[i].net for i in then) - sum(by_id[i].net for i in going)
                if gain > EPS:
                    hires.append({"skill": s, "hub": h, "net": gain, "starts": [i for i in then if i not in going],
                                  "drops": [i for i in going if i not in then]})
    return Plan(
        bets=results, people=people, lent=lent, net=sum(by_id[i].net for i in going), asked=sum(b.asks != "continue" for b in q.bets),
        pushed_out=sorted(before - set(going) - set(calls)), brought_in=sorted(set(going) - before - set(calls)),
        net_change=sum(by_id[i].net for i in going) - sum(by_id[i].net for i in before),
        next_hire=max(hires, key=lambda x: x["net"], default=None))


def _short(who: People, going, holds) -> list[dict]:
    return [{"skill": s, "hub": h, "weeks": math.ceil(f.short_by_hub[h] * 10 - 1e-6) / 10}
            for s, f in who.fits(going, holds).items() for h in HUBS if f.short_by_hub[h] > 0]
