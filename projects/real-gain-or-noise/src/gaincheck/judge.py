"""Decides which tested approach to build. Four checks can be switched on one by one; the advice is recomputed each time."""
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import combinations

from pydantic import BaseModel, ConfigDict, Field, field_validator
from scipy.special import betaincinv, ndtri, stdtrit

from .parse import Case, Run

ALPHA = 0.05
MIN_GROUPS = 10
COPY = 0.7
MASKED = re.compile(r"\d[\d.,/:-]*|\b(?:january|february|march|april|may|june|july|august|september|october|november|december|"
                    r"monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b")


class Checks(BaseModel):
    dropped: bool = False
    copies: bool = False
    groups: bool = False
    price: bool = False


class Settings(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    min_right: float = Field(80, ge=0, le=100)
    max_critical: float = Field(2, ge=0, le=100)
    max_seconds: float = Field(30, gt=0, le=1e6)
    wrong_cost: float = Field(6, ge=0, le=1e6)
    volume: int = Field(4000, ge=1, le=10**9)
    upkeep: dict[str, float] = Field(default_factory=dict, max_length=8)

    @field_validator("upkeep")
    @classmethod
    def sane(cls, v: dict[str, float]) -> dict[str, float]:
        if any(not 0 <= x <= 1e9 for x in v.values()):
            raise ValueError("Upkeep must be a number from 0 up.")
        return v


@dataclass(frozen=True)
class Diff:
    diff: float
    half: float
    groups: int


def _cluster(groups: list[list[float]], alpha: float) -> tuple[float, float]:
    """Mean over cases, with an error that lets cases of one group rise and fall together."""
    n, g = sum(map(len, groups)), len(groups)
    mean = sum(map(sum, groups)) / n
    if g < 2:
        return mean, math.inf
    spread = sum((sum(x) - mean * len(x)) ** 2 for x in groups)
    return mean, float(stdtrit(g - 1, 1 - alpha / 2)) * math.sqrt(g / (g - 1) * spread) / n


share_interval = _cluster


def upper_share(k: int, n: int) -> float:
    return 1.0 if k >= n else float(betaincinv(k + 1, n - k, 1 - ALPHA / 2))


def zero_faults_needed(k: int, limit: float) -> int | None:
    """Smallest number of cases at which k faults still rule out more than `limit`."""
    if limit <= 0:
        return None
    low, high = k + 1, 10**7
    if upper_share(k, high) > limit:
        return None
    while low < high:
        mid = (low + high) // 2
        low, high = (low, mid) if upper_share(k, mid) <= limit else (mid + 1, high)
    return low


def paired(a: dict[str, float], b: dict[str, float], group_of: dict[str, str], alpha: float) -> Diff:
    by = defaultdict(list)
    for c in sorted(a.keys() & b.keys()):
        by[group_of[c]].append(a[c] - b[c])
    if not by:
        return Diff(0.0, math.inf, 0)
    mean, half = _cluster(list(by.values()), alpha)
    return Diff(mean, half, len(by))


def _shingles(text: str) -> frozenset:
    words = re.findall(r"[^\W_]+|#", MASKED.sub("#", text.lower()))
    return frozenset(zip(words, words[1:], words[2:], strict=False)) or frozenset([tuple(words)])


def _overlap(a: frozenset, b: frozenset) -> float:
    same = len(a & b)
    return same / (len(a) + len(b) - same)


def near_copy(a: str, b: str) -> float:
    return _overlap(_shingles(a), _shingles(b))


def find_copies(cases: list[Case], tested: set[str]) -> list[dict]:
    tuning = [(c, _shingles(c.text)) for c in cases if c.tuning and c.text]
    out = []
    for c in cases:
        if c.case not in tested:
            continue
        if c.tuning:
            out.append({"case": c.case, "of": c.case, "likeness": 100, "text": c.text, "of_text": c.text})
            continue
        if not c.text:
            continue
        mine = _shingles(c.text)
        best, like = None, 0.0
        for t, theirs in tuning:
            x = _overlap(mine, theirs)
            if x > like:
                best, like = t, x
        if best and like >= COPY:
            out.append({"case": c.case, "of": best.case, "likeness": math.floor(like * 100), "text": c.text,
                        "of_text": best.text})
    return out


def cause_of(r: Run) -> str:
    steps = [s.partition("=") for s in r.trace.split(">") if s.strip()]
    if not steps:
        return "no trace in the log"
    for name, _, state in steps:
        if state.strip().lower() not in ("ok", ""):
            return f"{name.strip()}: {state.strip()}"
    return "every step ok, answer wrong"


def _p95(values: list[float]) -> float | None:
    return sorted(values)[math.ceil(0.95 * len(values)) - 1] if values else None


def _pct(x: float) -> float:
    return round(100 * x, 1)


def _more(groups: int, half: float, gap: float) -> int | None:
    """How many further groups would shrink the interval to the gap, if the gap stays as it is."""
    if not math.isfinite(half) or gap <= 1e-9:
        return None
    return max(0, math.ceil(groups * (half / gap) ** 2 - 1e-9) - groups, MIN_GROUPS - groups)


def judge(runs: list[Run], cases: list[Case], s: Settings, checks: Checks, fix: tuple[str, str] | None = None) -> dict:
    names = list(dict.fromkeys(r.approach for r in runs))
    group_of = {r.case: r.group for r in runs}
    copies = find_copies(cases, set(group_of))
    gone = {c["case"] for c in copies} if checks.copies else set()
    kept = [r for r in runs if r.case not in gone]
    all_cases = list(dict.fromkeys(r.case for r in kept))
    dropped_rows = [r for r in kept if r.outcome == "dropped"]

    approaches, loss, right_of = [], {}, {}
    for name in names:
        mine = [r for r in kept if r.approach == name]
        by_case = defaultdict(list)
        for r in mine:
            by_case[r.case].append(r)
        repeats = max(map(len, by_case.values()), default=0)
        absent = {c: repeats - len(by_case.get(c, [])) for c in all_cases}
        causes = Counter(cause_of(r) for r in mine if r.outcome != "right")
        hit = fix[1] if fix and fix[0] == name else None
        usual = sorted(r.seconds for r in mine if r.outcome == "right" and r.seconds is not None)

        rows, values, crit, costs, always = [], {}, set(), {}, 0
        seconds: list[float] = []
        scored = [r for r in mine if checks.dropped or r.outcome != "dropped"]
        run_cost = sum(r.cost for r in scored) / len(scored) if scored else 0.0
        by_scored = defaultdict(list)
        for r in scored:
            fixed = hit is not None and r.outcome != "right" and cause_of(r) == hit
            state = "right" if fixed else r.outcome
            by_scored[r.case].append((state, r.cost))
            rows.append((r.case, state))
            took = usual[len(usual) // 2] if fixed and usual else r.seconds
            if took is not None:
                seconds.append(took)
        if checks.dropped:
            for c in all_cases:
                fill = "right" if hit == "missing from the log" else "dropped"
                by_scored[c] += [(fill, run_cost)] * absent[c]
                rows += [(c, fill)] * absent[c]
        # A critical mistake is priced like any other: one in a hundred cases would swamp the comparison. It has its own limit.
        price = {"right": 0.0, "wrong": s.wrong_cost, "dropped": s.wrong_cost, "critical": s.wrong_cost}
        upkeep = s.upkeep.get(name, 0.0) / s.volume
        for c, got in by_scored.items():
            values[c] = sum(o == "right" for o, _ in got) / len(got)
            always += all(o == "right" for o, _ in got)
            if any(o == "critical" for o, _ in got):
                crit.add(c)
            costs[c] = sum(x + price[o] for o, x in got) / len(got) + upkeep
        n_missing = sum(absent.values())
        if checks.dropped and n_missing:
            causes["missing from the log"] += n_missing
        n = len(values)
        a = {"name": name, "cases": n, "runs": len(rows), "repeats": repeats,
             "dropped": sum(r.outcome == "dropped" for r in mine) + n_missing, "upkeep": s.upkeep.get(name, 0.0)}
        if not n:
            approaches.append(a | {"empty": True, "right": 0, "low": 0, "high": 100, "critical": 0, "critical_cases": 0,
                                   "critical_high": 100, "seconds": None, "run_cost": 0, "mistake_cost": 0, "total": 0,
                                   "always": None, "causes": [], "bars": []})
            loss[name], right_of[name] = {}, {}
            continue
        if checks.groups:
            by = defaultdict(list)
            for c, v in values.items():
                by[group_of[c]].append(v)
            q, half = _cluster(list(by.values()), ALPHA)
            units, k, m = len(by), len(crit), n
        else:
            q = sum(o == "right" for _, o in rows) / len(rows)
            half = -float(ndtri(ALPHA / 2)) * math.sqrt(q * (1 - q) / len(rows))
            units, k, m = len(rows), sum(o == "critical" for _, o in rows), len(rows)
        low, high = max(0.0, q - half), min(1.0, q + half)
        if half == 0 and q == 1:
            low = (ALPHA / 2) ** (1 / units)
        if half == 0 and q == 0:
            high = 1 - (ALPHA / 2) ** (1 / units)
        slow, crit_high = _p95(seconds), upper_share(k, m)
        enough = units >= MIN_GROUPS
        limit_c, limit_q = s.max_critical / 100, s.min_right / 100

        def bar(key: str, text: str, ok: bool, proven: bool, need: str = "") -> dict:
            return {"key": key, "text": text, "state": "met" if ok and proven else "open" if ok else "missed", "need": need}

        fine = zero_faults_needed(k, limit_c)
        eps = 1e-9
        bars = [
            bar("right", f"{_pct(q)}% right, needs {s.min_right:g}%", q >= limit_q - eps,
                limit_q == 0 or (low >= limit_q - eps and enough), f"could be as low as {_pct(low)}%"),
            bar("critical", f"{k} critical in {m}, limit {s.max_critical:g}%", k / m <= limit_c + eps,
                limit_c >= 1 or crit_high <= limit_c + eps, f"could be as many as {_pct(crit_high)}%"),
            bar("seconds", "no times in the log" if slow is None else f"{slow:g} s for the slowest 5%, limit {s.max_seconds:g} s",
                slow is None or slow <= s.max_seconds, slow is not None, "no times were logged"),
        ]
        run_only = sum(x for got in by_scored.values() for x in [sum(c for _, c in got) / len(got)]) / n
        total = sum(costs.values()) / n
        lost = defaultdict(float)
        for r in scored:
            if r.outcome != "right":
                lost[cause_of(r)] += price[r.outcome] / len(by_scored[r.case])
        if checks.dropped:
            for c, x in absent.items():
                lost["missing from the log"] += x * s.wrong_cost / len(by_scored[c])
        shown = [{"cause": c, "runs": x, "month": round(lost[c] / n * s.volume)}
                 for c, x in causes.items() if checks.dropped or lost[c]]
        approaches.append(a | {
            "empty": False, "right": _pct(q), "low": _pct(low), "high": _pct(high), "critical": _pct(k / m),
            "critical_cases": k, "critical_high": _pct(crit_high), "seconds": slow, "run_cost": round(run_only, 4),
            "mistake_cost": round(total - run_only - upkeep, 4), "total": round(total, 4),
            "always": _pct(always / n) if repeats > 1 else None, "bars": bars, "groups": len({group_of[c] for c in values}),
            "clean_cases_needed": None if fine is None else max(0, fine - m),
            "causes": sorted(shown, key=lambda c: (-c["month"], -c["runs"], c["cause"]))})
        loss[name], right_of[name] = costs, values

    pair_group = group_of if checks.groups else {c: c for c in group_of}
    return {
        "approaches": approaches,
        "advice": _advise(approaches, loss, right_of, pair_group, s, checks),
        "evidence": {
            "dropped": {"by": {a["name"]: a["dropped"] for a in approaches if a["dropped"]},
                        "examples": [{"approach": r.approach, "case": r.case, "run": r.run, "seconds": r.seconds,
                                      "trace": r.trace} for r in dropped_rows[:6]]},
            "copies": copies, "texts": len(cases),
            "groups": {"runs": len(kept), "cases": len(all_cases), "groups": len({group_of[c] for c in all_cases}),
                       "largest": Counter(group_of[c] for c in all_cases).most_common(1)[0] if all_cases else ("", 0)},
        },
    }


def _advise(approaches: list[dict], loss: dict, right_of: dict, group_of: dict, s: Settings, checks: Checks) -> dict:
    live = [a for a in approaches if not a["empty"]]
    passing = [a for a in live if all(b["state"] != "missed" for b in a["bars"])]
    none = {"pick": None, "status": "none", "open": [], "others": [], "clean_cases_needed": None, "level": None}
    if not passing:
        near = sorted(live, key=lambda a: (sum(b["state"] == "missed" for b in a["bars"]), -a["right"]))
        return none | {"others": [{"name": a["name"], "why": _missed(a), "kind": "bar"} for a in near]}
    # Counted over every tested approach, so that passing or failing a limit cannot change what counts as proof.
    pairs = max(1, len(live) * (len(live) - 1) // 2)
    alpha = ALPHA / pairs

    def beats(a: str, b: str) -> bool:
        d = paired(loss[a], loss[b], group_of, alpha)
        return d.groups >= MIN_GROUPS and d.diff + d.half < 0

    if checks.price:
        names = [a["name"] for a in passing]
        beaten = {b for a, b in combinations(names, 2) if beats(a, b)} | {a for a, b in combinations(names, 2) if beats(b, a)}
        pick = next(a for a in passing if a["name"] not in beaten)
    else:
        pick = max(passing, key=lambda a: a["right"])
    order = [a["name"] for a in approaches]
    others = []
    for a in live:
        if a is pick:
            continue
        d = paired(loss[a["name"]], loss[pick["name"]], group_of, alpha)
        q = paired(right_of[a["name"]], right_of[pick["name"]], group_of, alpha)
        entry = {"name": a["name"], "diff": round(d.diff, 4), "half": round(d.half, 4) if math.isfinite(d.half) else None,
                 "proven": d.groups >= MIN_GROUPS and abs(d.diff) > d.half, "points": _pct(q.diff),
                 "points_half": _pct(q.half) if math.isfinite(q.half) else None, "more_groups": None,
                 "month": round(d.diff * s.volume), "simpler": order.index(a["name"]) < order.index(pick["name"])}
        if a not in passing:
            entry |= {"kind": "bar", "why": _missed(a)}
        elif not checks.price:
            entry |= {"kind": "score", "why": f"Its score is {pick['right'] - a['right']:.1f} points lower."}
        elif d.groups < MIN_GROUPS:
            entry |= {"kind": "small",
                      "why": f"Only {d.groups} groups in the test. Below {MIN_GROUPS} nothing counts as proven here."}
        elif d.diff + d.half < 0:
            entry |= {"kind": "beaten",
                      "why": "It is proven cheaper than the pick, but another approach is proven cheaper still."}
        elif d.diff - d.half > 0:
            entry |= {"kind": "dearer", "why": "Proven to cost more in all."}
        elif d.diff < 0:
            entry |= {"kind": "open", "why": "It looks cheaper, but the lead could be chance.",
                      "more_groups": _more(d.groups, d.half, -d.diff)}
        else:
            entry |= {"kind": "no_gain", "why": "It looks dearer, and nothing shows it is worth its extra parts."
                      if not entry["simpler"] else "It looks dearer, though not proven so."}
        others.append(entry)
    loose = [b for b in pick["bars"] if b["state"] == "open"]
    status = "score" if not checks.price else "pilot" if loose else "build"
    return {"pick": pick["name"], "status": status, "open": loose, "others": others, "level": round(100 * (1 - alpha), 1),
            "clean_cases_needed": pick["clean_cases_needed"] if any(b["key"] == "critical" for b in loose) else None}


def _missed(a: dict) -> str:
    return "Misses a limit: " + "; ".join(b["text"] for b in a["bars"] if b["state"] == "missed") + "."
