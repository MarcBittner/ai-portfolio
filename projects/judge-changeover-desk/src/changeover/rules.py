"""What the new judge may publish, per skill and kind of work, and what a leader's page may then say."""
from collections import defaultdict
from dataclasses import dataclass
from math import sqrt

from .stats import Interval, interval, line, t95

MIN_PEOPLE = 8  # with ratings, or scored by both judges, before anything is concluded
MIN_GROUP = 5  # a leader's page never speaks about fewer people
BEFORE_WEEKS = 4
APART = 5  # points between two human ratings before their order counts
WORSE_BY = 5  # percentage points
MAX_RATED = 300


@dataclass(slots=True)
class Row:
    session: str
    week: int
    customer: str
    person: str
    work: str
    skill: str
    v3: float | None
    v4: float | None
    human: float | None
    kept: bool
    late: bool = False  # filled by a run that carries out a decision, so it is no evidence for that decision

    @property
    def who(self) -> tuple[str, str]:
        return self.customer, self.person


def per_person(pairs) -> dict:
    groups = defaultdict(list)
    for who, value in pairs:
        groups[who].append(value)
    return {who: sum(v) / len(v) for who, v in groups.items()}


def both(rows: list[Row]) -> list[Row]:
    return [r for r in rows if r.v3 is not None and r.v4 is not None and not r.late]


def shift_of(rows: list[Row]) -> Interval | None:
    return interval(list(per_person((r.who, r.v4 - r.v3) for r in both(rows)).values()))


def people_needed(sd: float, goal: float) -> int:
    n = 2
    while t95(n - 1) * sd / sqrt(n) > goal and n < 5000:
        n += 1
    return n


def held_out(rows: list[Row], x, y) -> list[tuple[Row, float]]:
    """Each row's miss when the line is fitted without that person. The sums over all rows are kept and one person's
    share is taken off, so a table of thousands of people needs one pass and not one pass for each person."""
    own = defaultdict(list)
    for r in rows:
        own[r.who].append(r)
    cx, cy = x(rows[0]), y(rows[0])  # near the data, so that taking off loses no digits

    def sums(part):
        points = [(x(r) - cx, y(r) - cy) for r in part]
        return (len(points), sum(p for p, _ in points), sum(q for _, q in points),
                sum(p * p for p, _ in points), sum(p * q for p, q in points))

    total, out = sums(rows), []
    for part in own.values():
        n, sx, sy, sxx, sxy = (t - s for t, s in zip(total, sums(part)))
        spread = sxx - sx * sx / n
        b = (sxy - sx * sy / n) / spread if spread > 1e-6 else 0.0
        a = (sy - b * sx) / n
        out += [(r, y(r) - cy - (a + b * (x(r) - cx))) for r in part]
    return out


def slices(rows: list[Row], miss: list[float]) -> dict[str, Interval]:
    """The mean miss for low, middle and high v4 scores and for each customer. A mean over everybody hides both."""
    ranked = sorted(zip(rows, miss), key=lambda p: p[0].v4)
    n = len(ranked)
    parts = {"low scores": ranked[: n // 3], "middle scores": ranked[n // 3: n - n // 3],
             "high scores": ranked[n - n // 3:]}
    parts |= {c: [p for p in ranked if p[0].customer == c] for c in sorted({r.customer for r in rows})}
    out = {}
    for name, part in parts.items():
        got = interval(list(per_person((r.who, e) for r, e in part).values()))
        if got and (got.n >= MIN_GROUP or name.endswith("scores")):
            out[name] = got
    return out


@dataclass(frozen=True)
class Bridge:
    a: float
    b: float
    miss: Interval  # held-out miss, by person
    parts: dict[str, Interval]

    def to_old(self, v4: float) -> float:
        return min(100.0, max(0.0, self.a + self.b * v4))

    @property
    def worst(self) -> tuple[str, Interval]:
        return max(self.parts.items(), key=lambda kv: abs(kv[1].mean))


def bridge_of(rows: list[Row]) -> Bridge | None:
    rows = both(rows)
    if len({r.who for r in rows}) < 3:
        return None
    a, b = line([(r.v4, r.v3) for r in rows])
    missed = held_out(rows, lambda r: r.v4, lambda r: r.v3)
    order, miss = [r for r, _ in missed], [e for _, e in missed]
    return Bridge(a, b, interval(list(per_person((r.who, e) for r, e in missed).values())), slices(order, miss))


def against_people(rows: list[Row]) -> dict | None:
    """Of the pairs of sessions the human raters set apart, the share each judge puts in the same order.
    Order ignores an offset or a bend in the scale: those are the bridge's business, not a sign of a worse judge."""
    rated = [r for r in both(rows) if r.human is not None]
    if len({r.who for r in rated}) < MIN_PEOPLE:
        return None
    rated = rated[:: len(rated) // MAX_RATED + 1]
    tally = defaultdict(lambda: [0.0, 0.0, 0])
    for i, r in enumerate(rated):
        for s in rated[i + 1:]:
            if abs(r.human - s.human) < APART:
                continue
            up = r.human > s.human
            hits = [0.5 if x == y else float((x > y) == up) for x, y in ((r.v3, s.v3), (r.v4, s.v4))]
            for who in {r.who, s.who}:
                t = tally[who]
                t[0], t[1], t[2] = t[0] + hits[0], t[1] + hits[1], t[2] + 1
    if len(tally) < MIN_PEOPLE:
        return None
    gap = interval([100 * (old - new) / n for old, new, n in tally.values()])
    total = sum(n for *_, n in tally.values())
    # Each pair belongs to two people, so the spread of the overall share is twice that of the people's own shares.
    return {"old": 100 * sum(o for o, *_ in tally.values()) / total,
            "new": 100 * sum(n for _, n, _ in tally.values()) / total, "low": gap.mean - 2 * gap.half,
            "gap": gap.mean, "n": len(tally)}


def order_of(rows: list[Row]) -> list[Row]:
    return sorted(rows, key=lambda r: (r.week, r.customer, r.person, r.session))


def judge_cell(rows: list[Row], tolerance: float, start: int) -> dict:
    """One decision for one skill in one kind of work. `start` is the first week that only v4 has scored."""
    shift, people = shift_of(rows), against_people(rows)
    bridge = bridge_of(rows) if shift else None
    customers = sorted({r.customer for r in rows})
    out = {
        "shift": shift.view() if shift else None,
        "people": people and {"old": round(people["old"]), "new": round(people["new"]), "n": people["n"]},
        "bridge": bridge and {"a": round(bridge.a, 2), "b": round(bridge.b, 3), "worst": bridge.worst[0],
                              "miss": round(bridge.worst[1].mean, 1),
                              "parts": {k: round(v.mean, 1) for k, v in bridge.parts.items()}},
        "need": None, "job": None,
    }

    def decide(verdict, jobs=(), kind=None, methods=None, need=None):
        jobs = order_of(jobs)
        out.update(verdict=verdict, need=need, methods=methods or {c: verdict for c in customers},
                   job={"kind": kind, "todo": len(jobs)} if kind else None)
        return out | {"_rows": jobs, "_bridge": bridge, "_shift": shift}

    if people is None:
        return decide("rate")
    if people["low"] > 0 and people["gap"] >= WORSE_BY:
        return decide("keep", [r for r in rows if r.week >= start and r.v3 is None], "keep")
    pairs = both(rows)
    plain = slices(pairs, [r.v3 - r.v4 for r in pairs])
    if -tolerance <= shift.low and shift.high <= tolerance and all(abs(p.mean) <= tolerance for p in plain.values()):
        return decide("as_is")
    # A slice that is off beyond doubt settles it: more people would only confirm it.
    broken = any(p.low > tolerance or p.high < -tolerance for p in bridge.parts.values())
    if not broken and bridge.miss.half > tolerance / 2:
        have = bridge.miss.n
        need = max(people_needed(bridge.miss.sd, tolerance / 2), have + 1)
        done = {r.who for r in pairs}
        weeks = {r.week for r in pairs}
        spare = [r for r in rows if r.week in weeks and r.v3 is not None and r.v4 is None and r.kept
                 and r.who not in done]
        add = set(sorted({r.who for r in spare}, key=lambda w: (w[1], w[0]))[: need - have])
        return decide("more", [r for r in spare if r.who in add], "more", need=need)
    if not broken and abs(bridge.worst[1].mean) <= tolerance:
        return decide("bridge")
    before = [r for r in rows if r.week < start and (r.v4 is None or r.late)]
    gone = {r.customer for r in before if not r.kept}
    methods = {c: "new_series" if c in gone else "rescore" for c in customers}
    return decide("rescore", [r for r in before if r.customer not in gone and r.v4 is None], "rescore", methods)


def leader_line(rows: list[Row], method: str, start: int, bridge: Bridge | None = None,
                shift: Interval | None = None) -> dict:
    """The sentence on one leader's page: the last weeks against the four before, person by person."""
    old, new = (lambda r: r.v3), (lambda r: r.v4)
    if method == "bridge":
        before, after = old, lambda r: None if r.v4 is None else bridge.to_old(r.v4)
    else:
        before, after = {"rescore": (new, new), "keep": (old, old)}.get(method, (old, new))
    groups = {}
    for name, value, weeks in (("before", before, range(start - BEFORE_WEEKS, start)), ("after", after, None)):
        groups[name] = per_person((r.who, value(r)) for r in rows if value(r) is not None
                                  and (r.week in weeks if weeks else r.week >= start))
    who = groups["before"].keys() & groups["after"].keys()
    out = {"method": method, "people": len(who), "change": None, "low": None, "high": None}
    if len(who) < MIN_GROUP:
        return out | {"word": "hidden"}
    if method == "new_series":
        return out | {"word": "new series"}
    got = interval([groups["after"][w] - groups["before"][w] for w in sorted(who)])
    half = got.half
    if method == "bridge":
        half = sqrt(half ** 2 + bridge.miss.half ** 2)
    if method == "as_is" and shift:
        half += max(abs(shift.low), abs(shift.high))
    low, high = got.mean - half, got.mean + half
    word = "up" if low > 0 else "down" if high < 0 else "no clear change"
    return out | {"word": word, "change": round(got.mean, 1), "low": round(low, 1), "high": round(high, 1)}
