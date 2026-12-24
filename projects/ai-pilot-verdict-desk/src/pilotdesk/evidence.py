"""What a case log can prove. Every call (pays, does not pay, within the limit, worse) is wrong at most about 1 time in 20."""
import math
from collections import defaultdict
from statistics import NormalDist, fmean, stdev

from scipy.special import stdtrit

from .log import Case

MIN_CELL = 3
MIN_REVIEWERS = 4
MIN_COVERAGE = 0.5
MAX_REVIEWERS = 200
Z = NormalDist().inv_cdf(0.95)
POWER_Z = NormalDist().inv_cdf(0.80)


def t95(df: int) -> float:
    return float(stdtrit(df, 0.95))


def _by_arm(cases: list[Case], key) -> dict:
    cells: dict = defaultdict(lambda: {"ai": [], "usual": []})
    for c in cases:
        cells[key(c)][c.arm].append(c)
    return cells


def _total(c: Case) -> float:
    return c.minutes + c.rework


def _gap(cell: dict[str, list[Case]], minutes) -> float:
    return fmean(map(minutes, cell["usual"])) - fmean(map(minutes, cell["ai"]))


def time_saved(cases: list[Case]) -> dict:
    """Minutes saved per case, first as a sponsor would report it, then compared more and more fairly."""
    arms = _by_arm(cases, lambda c: 0)[0]
    out: dict = {"reported": None, "with_rework": None, "same_kind": None, "fair": None, "lo": None, "hi": None,
                 "sd": None, "coverage": 0.0, "by_reviewer": [], "usual_minutes": None,
                 "reviewers": len({c.reviewer for c in cases})}
    if not arms["ai"] or not arms["usual"]:
        return out
    out["reported"] = _gap(arms, lambda c: c.minutes)
    out["with_rework"] = _gap(arms, _total)
    out["usual_minutes"] = fmean(map(_total, arms["usual"]))

    kinds = _by_arm(cases, lambda c: c.kind)
    share = {k: (len(v["ai"]) + len(v["usual"])) / len(cases) for k, v in kinds.items()}
    both = {k: v for k, v in kinds.items() if v["ai"] and v["usual"]}
    if both:
        out["same_kind"] = sum(share[k] * _gap(v, _total) for k, v in both.items()) / sum(share[k] for k in both)

    cells = _by_arm(cases, lambda c: (c.reviewer, c.kind))
    covered = 0.0
    for r in sorted({c.reviewer for c in cases}):
        own = {k: v for (who, k), v in cells.items() if who == r and min(len(v["ai"]), len(v["usual"])) >= MIN_CELL}
        weight = sum(share[k] for k in own)
        covered += weight
        if own:
            out["by_reviewer"].append(
                {"reviewer": r, "saving": sum(share[k] * _gap(v, _total) for k, v in own.items()) / weight})
    out["coverage"] = covered / out["reviewers"]
    savings = [r["saving"] for r in out["by_reviewer"]]
    if len(savings) >= MIN_REVIEWERS and out["coverage"] >= MIN_COVERAGE:
        # Reviewers, not cases, are the sample: going live means reaching reviewers who were not in the pilot.
        half = t95(len(savings) - 1) * stdev(savings) / math.sqrt(len(savings))
        out["fair"] = fmean(savings)
        out["lo"], out["hi"], out["sd"] = out["fair"] - half, out["fair"] + half, stdev(savings)
    return out


def quality(cases: list[Case], margin: float) -> dict:
    """Extra wrong results with AI, as a share of cases, compared within the same kind of case and member group."""
    read = [c for c in cases if c.read]
    n = {a: sum(c.arm == a for c in read) for a in ("ai", "usual")}
    wrong = {a: sum(c.arm == a and c.read == "wrong" for c in read) for a in ("ai", "usual")}
    out = {"ai_reads": n["ai"], "usual_reads": n["usual"], "ai_wrong": wrong["ai"], "usual_wrong": wrong["usual"],
           "diff": None, "lo": None, "hi": None, "status": "unsure"}
    # One added right and one added wrong result per arm, so that a handful of clean reads is not proof.
    spread = {a: (p := (wrong[a] + 1) / (n[a] + 2)) * (1 - p) for a in n}
    weights = diff = var = 0.0
    for cell in _by_arm(read, lambda c: (c.kind, c.group)).values():
        a, u = len(cell["ai"]), len(cell["usual"])
        if not a or not u:
            continue
        w = a * u / (a + u)
        weights += w
        diff += w * (sum(c.read == "wrong" for c in cell["ai"]) / a - sum(c.read == "wrong" for c in cell["usual"]) / u)
        var += w * w * (spread["ai"] / a + spread["usual"] / u)
    if not weights:
        return out
    diff /= weights
    half = Z * math.sqrt(var) / weights
    out |= {"diff": diff, "lo": diff - half, "hi": diff + half}
    if out["hi"] <= margin:
        out["status"] = "within"
    elif out["lo"] > 0:
        out["status"] = "worse"
    return out


def reads_per_arm(usual_rate: float, margin: float) -> int:
    """Second reads per arm that give a clear answer 4 times in 5 when AI is truly no worse."""
    return math.ceil(2 * usual_rate * (1 - usual_rate) * ((Z + POWER_Z) / margin) ** 2)


def reviewers_needed(saving: float, break_even: float, sd: float, now: int) -> int | None:
    """Reviewers for a clear answer 4 times in 5, if the saving and its spread stay as they are."""
    if saving <= break_even:
        return None
    for n in range(now + 1, MAX_REVIEWERS + 1):
        if (t95(n - 1) + float(stdtrit(n - 1, 0.80))) * sd / math.sqrt(n) <= saving - break_even:
            return n
    return None
