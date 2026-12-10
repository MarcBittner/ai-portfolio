"""Agent-written against hand-written, per area. Deterministic: the bootstrap is seeded by key."""

import random
import statistics
import zlib

MIN_ARM = 20
RESAMPLES = 800

VERDICTS = {
    "TIGHTEN": (
        "Tighten the bar",
        "Agent-written changes escape more defects or need more rework than hand-written ones.",
    ),
    "SLOW_REVIEW": (
        "Fix review cost",
        "Quality holds, but agent-written changes take clearly longer to review.",
    ),
    "EXPAND": (
        "Use agents more",
        "Review is clearly faster and defects and rework are not measurably worse.",
    ),
    "NO_DIFFERENCE": ("Keep as is", "No clear difference. Same bar for both."),
    "TOO_LITTLE": ("No call yet", "Too few changes on one side to compare."),
}

NEXT_STEP = {
    "TIGHTEN": "Test-first lab on this codebase: the agent writes a test that fails without the change before it writes the change, and a second reviewer signs off on agent-written changes.",
    "SLOW_REVIEW": "Review-gate workshop: cap diff size for agent tasks, have the agent attach the spec and test evidence to each change, and add an AI review pass before a human looks.",
    "EXPAND": "Write this team's workflow up as the portfolio playbook, keep the current review bar, and pair them with the next company that starts.",
    "NO_DIFFERENCE": "No workshop needed now. Look again next quarter.",
    "TOO_LITTLE": "Pilot just started. Set up the measurement and do not report a productivity number for this company yet.",
}


def rate(rows: list[dict], key: str) -> float:
    return sum(r[key] for r in rows) / len(rows)


def pct(x: float) -> int:
    return round(x * 100)


def _interval(agent: list, hand: list, stat, rng: random.Random) -> tuple[float, float]:
    out = sorted(
        stat(rng.choices(agent, k=len(agent)), rng.choices(hand, k=len(hand)))
        for _ in range(RESAMPLES)
    )
    return out[int(0.025 * RESAMPLES)], out[int(0.975 * RESAMPLES) - 1]


def _defect_gap(a, h):
    return rate(a, "defect") - rate(h, "defect")


def _rework_gap(a, h):
    return rate(a, "rework") - rate(h, "rework")


def _review_ratio(a, h):
    return statistics.median(r["review_h"] for r in a) / statistics.median(r["review_h"] for r in h)


def side(rows: list[dict]) -> dict:
    if not rows:
        return {"n": 0}
    return {
        "n": len(rows),
        "defect_pct": pct(rate(rows, "defect")),
        "rework_pct": pct(rate(rows, "rework")),
        "review_h": round(statistics.median(r["review_h"] for r in rows), 1),
        "tests_pct": pct(rate(rows, "tests")),
    }


def measure(key: str, changes: list[dict]) -> dict:
    mine = [c for c in changes if c["area"] == key]
    agent = [c for c in mine if c["agent"]]
    hand = [c for c in mine if not c["agent"]]
    res = {"area": key, "agent": side(agent), "hand": side(hand)}
    if min(len(agent), len(hand)) < MIN_ARM:
        verdict = "TOO_LITTLE"
    else:
        rng = random.Random(zlib.crc32(key.encode()))
        d_lo, d_hi = _interval(agent, hand, _defect_gap, rng)
        w_lo, w_hi = _interval(agent, hand, _rework_gap, rng)
        v_lo, v_hi = _interval(agent, hand, _review_ratio, rng)
        res["defect_gap_ci"] = [pct(d_lo), pct(d_hi)]
        res["rework_gap_ci"] = [pct(w_lo), pct(w_hi)]
        res["review_ratio_ci"] = [round(v_lo, 2), round(v_hi, 2)]
        if d_lo > 0 or w_lo > 0:
            verdict = "TIGHTEN"
        elif v_lo > 1.15:
            verdict = "SLOW_REVIEW"
        elif v_hi < 0.85:
            verdict = "EXPAND"
        else:
            verdict = "NO_DIFFERENCE"
    label, reason = VERDICTS[verdict]
    return {**res, "verdict": verdict, "label": label, "reason": reason, "next": NEXT_STEP[verdict]}


def split_by_employment(changes: list[dict]) -> list[dict]:
    """One standard for a blended team: the same measures for full-time staff and contractors."""
    out = []
    for kind in ("full-time", "contractor"):
        for agent in (True, False):
            rows = [c for c in changes if c["employment"] == kind and c["agent"] is agent]
            out.append({"employment": kind, "written_by": "agent" if agent else "hand", **side(rows)})
    return out


def bar_misses(key: str, changes: list[dict], limit: int = 5) -> list[dict]:
    """Agent-written changes that merged without tests and then escaped a defect."""
    rows = [c for c in changes if c["area"] == key and c["agent"] and c["defect"] and not c["tests"]]
    return sorted(rows, key=lambda c: c["id"])[:limit]
