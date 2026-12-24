"""The release call for one patient group, and the plan for the nurses' reading hours. Plain arithmetic, no model."""
import math
from functools import lru_cache
from typing import NamedTuple

from pydantic import BaseModel, ConfigDict, Field

ALPHA = 0.05
Z = 1.6448536269514722
MAX_CASES = 5000


class Case(NamedTuple):
    id: str
    live_judge: str
    new_judge: str
    live_nurse: str | None
    new_nurse: str | None
    live_seconds: float
    new_seconds: float
    live_cost: float
    new_cost: float
    source: str = ""
    live_output: str = ""
    new_output: str = ""

    @property
    def read(self) -> bool:
        return self.new_nurse is not None

    @property
    def flagged(self) -> bool:
        return "critical" in (self.live_judge, self.new_judge)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class TaskRule(Strict):
    limit: float = Field(2, ge=0.5, le=20)
    max_seconds: float = Field(30, gt=0, le=3600)
    contract: bool = True
    by_hand_minutes: float = Field(6, ge=0, le=240)


class Settings(Strict):
    hours: float = Field(20, ge=0, le=400)
    read_minutes: float = Field(8, ge=1, le=120)
    margin: float = Field(5, ge=0, le=50)
    fix_minutes: float = Field(3, ge=0, le=60)
    nurse_rate: float = Field(48, ge=0, le=500)
    tasks: dict[str, TaskRule] = {}
    volumes: dict[str, int] = {}


def _tail(c: int, n: int, p: float) -> float:
    """P(at most c errors in n reads) when the true rate is p."""
    if c >= n or p <= 0:
        return 1.0
    if p >= 1:
        return 0.0
    lp, lq = math.log(p), math.log1p(-p)
    return min(1.0, sum(math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * lp + (n - i) * lq)
                        for i in range(c + 1)))


def _solve(f) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) else (lo, mid)
    return (lo + hi) / 2


@lru_cache(4096)
def upper(c: int, n: int) -> float:
    """Highest error rate still plausible (exact one-sided 95% bound)."""
    return 1.0 if c >= n else _solve(lambda p: _tail(c, n, p) > ALPHA)


@lru_cache(4096)
def lower(c: int, n: int) -> float:
    return 0.0 if c == 0 else _solve(lambda p: 1 - _tail(c - 1, n, p) < ALPHA)


@lru_cache(4096)
def reads_needed(c: int, limit: float, stop: int = 10**6) -> int:
    """Fewest reads that clear the limit with c errors among them; more than `stop` is returned as stop + 1."""
    lo, hi = c, c + 1
    while _tail(c, hi, limit) > ALPHA:
        lo, hi = hi, hi * 2
        if lo > stop:
            return stop + 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if _tail(c, mid, limit) > ALPHA else (lo, mid)
    return hi


def paired_lower(only_live: int, only_new: int, n: int) -> float:
    """Lower 95% bound of the change in usable output, both models on the same cases (Agresti and Min)."""
    b, c, total = only_live + 0.5, only_new + 0.5, n + 2
    return (c - b) / total - Z * math.sqrt(b + c - (c - b) ** 2 / total) / total


def clean_chance(c: int, n: int, k: int) -> float:
    """Chance that the next k reads are all clean, after c errors in n."""
    return math.prod((n - c + 0.5 + i) / (n + 1 + i) for i in range(k))


@lru_cache(256)
def wrong_clear(limit: float, pool: int) -> float:
    """Chance that a model sitting exactly on the limit is cleared at some point while reading up to `pool` cases."""
    odds = limit / (1 - limit)
    alive, base, cleared = [1.0], 0, 0.0  # alive[i]: not cleared yet, with base + i errors
    c, exact, tail = 0, 1.0, 1.0  # P(c errors) and P(at most c) in n reads; c - 1 errors are already allowed
    for n in range(1, pool + 1):
        step = [0.0] * (len(alive) + 1)
        for i, p in enumerate(alive):
            step[i] += p * (1 - limit)
            step[i + 1] += p * limit
        tail -= limit * exact
        exact *= n / (n - c) * (1 - limit) if n > c else 0.0
        while tail <= ALPHA:
            exact *= (n - c) / (c + 1) * odds
            c += 1
            tail += exact
        gone = max(0, min(c - base, len(step)))
        cleared += sum(step[:gone])
        alive, base = step[gone:] or [0.0], base + gone
        while len(alive) > 1 and alive[-1] < 1e-12:
            alive.pop()
    return cleared


def p95(values: list[float]) -> float:
    return sorted(values)[math.ceil(0.95 * len(values)) - 1]


def _side(cases: list[Case], side: str) -> dict:
    judge, nurse = f"{side}_judge", f"{side}_nurse"
    final = [getattr(c, nurse) or getattr(c, judge) for c in cases]
    drawn = [c for c in cases if c.read and not c.flagged]
    drawn_critical = sum(getattr(c, nurse) == "critical" for c in drawn)
    flag_critical = sum(c.flagged and getattr(c, nurse) == "critical" for c in cases)
    open_flags = sum(not c.read and getattr(c, judge) == "critical" for c in cases)
    rest = sum(not c.flagged for c in cases)
    share = drawn_critical / len(drawn) if drawn else 0.0
    found = flag_critical + drawn_critical
    # A flag the nurse cleared was picked by the judge, not by chance, so it is no evidence about the others.
    proof = len(drawn) + flag_critical
    return {"critical": found, "proof": proof, "open_flags": open_flags,
            "caught": sum(getattr(c, nurse) == "critical" and getattr(c, judge) == "critical" for c in cases),
            "upper": upper(found, proof),
            "over": (flag_critical + rest * lower(drawn_critical, len(drawn))) / len(cases),
            "estimate": (flag_critical + open_flags + rest * share) / len(cases),
            "usable": sum(v == "ok" for v in final) / len(cases), "final": final,
            "p95": p95([getattr(c, f"{side}_seconds") for c in cases]),
            "cost": sum(getattr(c, f"{side}_cost") for c in cases) / len(cases)}


def _reason(call: str, blocker: str, r: dict, rule: TaskRule, s: Settings) -> str:
    new, live, lim = r["new"], r["live"], f"{rule.limit:g} in 100"
    n_err = f"{new['critical']} critical error{'' if new['critical'] == 1 else 's'}"
    if call == "person":
        return (f"The live model made {live['critical']} critical errors in the cases read, so its rate is almost certainly above {lim}, "
                f"and the new model is not cleared either.")
    if call == "switch":
        out = f"{n_err} in {new['proof']} reads that count. That rules out more than {lim}, with 95% confidence."
        return out if r["money"]["net"] > 0 else out + " It does not save money, but the live model is over the limit."
    if call == "read":
        if new["open_flags"]:
            return f"Cases flagged by the automatic judge and not read yet: {new['open_flags']}. Read those first."
        return f"{n_err} in {new['proof']} reads that count. {r['short']} more clean reads would rule out more than {lim}."
    if blocker == "safety" and not new["critical"]:
        return (f"{n_err} in {new['proof']} reads that count, but {r['cases']} test cases are too few to rule out more than "
                f"{lim}. Add test cases.")
    if blocker == "money" and r["money"]["saving"] <= 0:
        rise = -r["money"]["saving"]
        return f"The model bill {f'rises by ${rise:,.0f} a month' if rise > 0 else 'does not fall'}, so there is nothing to gain."
    return {
        "contract": "The new model's vendor has not signed the patient-data agreement. More reading cannot fix that.",
        "safety": f"{n_err} in {new['proof']} reads that count. The {r['cases']} test cases can no longer show it stays "
                  f"under {lim}. Fix the model, then test on new cases.",
        "quality": f"Usable without edits fell from {live['usable']:.1%} to {new['usable']:.1%}. The drop could be as large "
                   f"as {max(0.0, -r['quality_lower']) * 100:.1f} points; {s.margin:g} are allowed.",
        "speed": f"The slowest 5 in 100 answers take {new['p95']:.1f} s or more. The limit is {rule.max_seconds:g} s.",
        "money": f"The model bill falls by ${r['money']['saving']:,.0f} a month, but nurses would spend "
                 f"${r['money']['fixing']:,.0f} fixing the extra small errors.",
    }[blocker]


def assess(cell_id: str, cases: list[Case], s: Settings) -> dict:
    task, group = cell_id.split("|", 1)
    rule, volume, n = s.tasks[task], s.volumes[cell_id], len(cases)
    limit = rule.limit / 100
    live, new = _side(cases, "live"), _side(cases, "new")
    pairs = list(zip(live.pop("final"), new.pop("final"), strict=True))
    only_live = sum(a == "ok" != b for a, b in pairs)
    only_new = sum(b == "ok" != a for a, b in pairs)
    drop = max(0.0, live["usable"] - new["usable"])
    saving = volume * (live["cost"] - new["cost"])
    fixing = volume * drop * s.fix_minutes / 60 * s.nurse_rate
    needed = reads_needed(new["critical"], limit, MAX_CASES)
    more = max(0, needed - new["proof"])
    r = {"id": cell_id, "task": task, "group": group, "cases": n, "reads": sum(c.read for c in cases), "volume": volume,
         "live": live, "new": new, "limit": rule.limit, "needed": needed, "only_live": only_live, "only_new": only_new,
         "quality_lower": paired_lower(only_live, only_new, n),
         "short": more + new["open_flags"],
         "money": {"saving": saving, "fixing": fixing, "net": saving - fixing},
         "wrong_clear": wrong_clear(limit, n)}
    live_over = live["over"] > limit
    by_hand = volume * rule.by_hand_minutes / 60
    unread_drawn = sum(not c.read and not c.flagged for c in cases)
    checks = [
        ("contract", rule.contract),
        ("safety", more <= unread_drawn),
        ("quality", r["quality_lower"] >= -s.margin / 100),
        ("speed", new["p95"] <= rule.max_seconds),
        # Safety beats money: a cleared model may replace one that is over the limit even at a loss.
        ("money", live_over or r["money"]["net"] > 0),
    ]
    blocker = next((name for name, ok in checks if not ok), "")
    if blocker or r["short"]:
        call = "person" if live_over else "keep" if blocker else "read"
    else:
        call = "switch"
    r["checks"] = [{"name": k, "state": "short" if k == "safety" and ok and r["short"] else "pass" if ok else "fail"}
                   for k, ok in checks]
    r["call"], r["blocker"] = call, blocker
    r["person_hours"] = by_hand if call == "person" else 0.0
    r["readable"] = not blocker and r["short"] > 0
    read_flags = [c for c in cases if c.read and c.new_judge == "critical"]
    cleared = sum(c.new_nurse != "critical" for c in read_flags)
    r["chance"] = (clean_chance(new["critical"], new["proof"], more)
                   * ((cleared + 0.5) / (len(read_flags) + 1)) ** new["open_flags"]) if r["readable"] else 0.0
    r["gain"] = r["money"]["net"] + (by_hand * s.nurse_rate if live_over else 0)
    r["reason"] = _reason(call, blocker, r, rule, s)
    return r


def plan(cells: list[dict], s: Settings) -> dict:
    """Which groups to read to the end this week. Half a group decides nothing, so it is all or none for each."""
    capacity = int(s.hours * 60 / s.read_minutes + 1e-9)
    wanted = [c for c in cells if c.get("readable", True) and c["gain"] > 0]
    best: dict[int, tuple[float, tuple[int, ...]]] = {0: (0.0, ())}
    for i, c in enumerate(wanted):
        for used, (value, picked) in list(best.items()):
            total = used + c["short"]
            worth = value + c["gain"] * c["chance"]
            if total <= capacity and (total not in best or best[total][0] < worth):
                best[total] = (worth, (*picked, i))
    used, (value, picked) = max(best.items(), key=lambda kv: (kv[1][0], -kv[0]))
    waiting = [wanted[i] for i in range(len(wanted)) if i not in picked]
    short = [c for c in cells if c["short"] > 0 and c.get("blocker", "") in ("", "money")]
    each = capacity // len(short) if short else 0
    return {"capacity": capacity, "used": used, "left": capacity - used, "value": value,
            "picks": [{"id": wanted[i]["id"], "reads": wanted[i]["short"], "gain": wanted[i]["gain"],
                       "chance": wanted[i]["chance"], "hours": wanted[i]["short"] * s.read_minutes / 60} for i in picked],
            "waiting": [{"id": c["id"], "reads": c["short"], "hours": c["short"] * s.read_minutes / 60} for c in waiting],
            "even": {"groups": len(short), "each": each, "closed": sum(c["short"] <= each for c in short)}}


def summary(cells: list[dict]) -> dict:
    """The average everybody quotes, and what following it would do."""
    total = sum(c["cases"] for c in cells)
    everywhere = {"net": sum(c["money"]["net"] for c in cells),
                  "critical": sum(c["volume"] * c["new"]["estimate"] for c in cells),
                  "worst": sum(c["volume"] * c["new"]["upper"] for c in cells)}
    kept = [(c["volume"], c["new" if c["call"] == "switch" else "live"]) for c in cells if c["call"] != "person"]
    route = {"net": sum(c["money"]["net"] for c in cells if c["call"] == "switch"),
             "critical": sum(volume * side["estimate"] for volume, side in kept),
             "worst": sum(volume * side["upper"] for volume, side in kept)}
    flags = [c["new"] for c in cells] + [c["live"] for c in cells]
    return {"live_usable": sum(c["live"]["usable"] * c["cases"] for c in cells) / total,
            "new_usable": sum(c["new"]["usable"] * c["cases"] for c in cells) / total,
            "live_cost": sum(c["live"]["cost"] * c["volume"] for c in cells),
            "new_cost": sum(c["new"]["cost"] * c["volume"] for c in cells),
            "everywhere": everywhere, "route": route,
            "person_hours": sum(c["person_hours"] for c in cells),
            "judge": {"found": sum(f["critical"] for f in flags), "caught": sum(f["caught"] for f in flags)},
            "calls": {k: sum(c["call"] == k for c in cells) for k in ("switch", "read", "keep", "person")}}
