"""Invented machines, thinning units and check plots, and what each release does on them."""
import math
import random
from functools import cache, lru_cache

from .vision import CONDITIONS, RELEASES, measure, slice_points

DIAMETER_LIMIT_IN = 16.0
STEMS_PER_PLOT = 60
STEMS_PER_CONDITION = 15

MACHINES = [
    {"id": "FB-01", "unit": "Unit 14, North Ridge", "release": "3.0", "condition": "clear", "drift": 0.0,
     "backlog_h": 0},
    {"id": "FB-02", "unit": "Unit 14, North Ridge", "release": "3.0", "condition": "dust", "drift": 0.0,
     "backlog_h": 2},
    {"id": "FB-03", "unit": "Unit 9, Cold Creek", "release": "3.0", "condition": "brush", "drift": 0.0,
     "backlog_h": 0},
    {"id": "HV-04", "unit": "Unit 9, Cold Creek", "release": "3.0", "condition": "dusk", "drift": 0.0,
     "backlog_h": 31},
    {"id": "FB-05", "unit": "Unit 22, Bear Saddle", "release": "3.0", "condition": "slope", "drift": 0.0,
     "backlog_h": 5},
    {"id": "HV-06", "unit": "Unit 22, Bear Saddle", "release": "3.0", "condition": "clear", "drift": 0.055,
     "backlog_h": 0},
    {"id": "FB-07", "unit": "Unit 3, Juniper Flat", "release": "3.0", "condition": "clear", "drift": 0.0,
     "backlog_h": 0},
    {"id": "FB-08", "unit": "Unit 3, Juniper Flat", "release": "3.0", "condition": "dust", "drift": 0.0,
     "backlog_h": 1},
]

GATE = {"bias_in": 0.5, "p90_in": 1.5, "unmeasured_pct": 15.0, "wrong_side_pct": 6.0}


def true_dbh(seed: str) -> float:
    return random.Random(f"{seed}:dbh").triangular(7, 28, 15)


@lru_cache(maxsize=512)
def stem(machine_id: str, index: int, release: str, condition: str = "", drift: float | None = None) -> dict:
    m = next(m for m in MACHINES if m["id"] == machine_id)
    condition = condition or m["condition"]
    drift = m["drift"] if drift is None else drift
    seed = f"{machine_id}:{condition}:{index}"
    truth = true_dbh(seed)
    pts = slice_points(seed, truth, condition, drift)
    return {"truth": truth, "points": pts, **measure(pts, release, seed)}


def score(rows: list[dict]) -> dict:
    """Error of measured stems against the hand-taped diameter."""
    errs = [r["dbh"] - r["truth"] for r in rows if r["dbh"] is not None]
    wrong = sum((r["dbh"] < DIAMETER_LIMIT_IN) != (r["truth"] < DIAMETER_LIMIT_IN)
                for r in rows if r["dbh"] is not None)
    ranked = sorted(map(abs, errs))
    return {
        "stems": len(rows),
        "bias_in": round(math.fsum(errs) / len(errs), 2) if errs else 0.0,
        "p90_in": round(ranked[math.ceil(0.9 * len(ranked)) - 1], 2) if ranked else 0.0,
        "unmeasured_pct": round(100 * (len(rows) - len(errs)) / len(rows), 1),
        "wrong_side_pct": round(100 * wrong / len(errs), 1) if errs else 0.0,
    }


def failures(s: dict) -> list[str]:
    out = []
    if abs(s["bias_in"]) > GATE["bias_in"]:
        out.append(f"average error {s['bias_in']:+.2f} in")
    if s["p90_in"] > GATE["p90_in"]:
        out.append(f"9 in 10 stems only within {s['p90_in']:.2f} in")
    if s["unmeasured_pct"] > GATE["unmeasured_pct"]:
        out.append(f"{s['unmeasured_pct']:.1f}% of stems not measured")
    if s["wrong_side_pct"] > GATE["wrong_side_pct"]:
        out.append(f"{s['wrong_side_pct']:.1f}% on the wrong side of the diameter limit")
    return out


@cache
def release_check(release: str) -> dict:
    rows = []
    for key, cond in CONDITIONS.items():
        stems = [stem(m["id"], i, release, key, 0.0) for m in MACHINES for i in range(STEMS_PER_CONDITION)]
        s = score(stems)
        rows.append({"condition": key, "label": cond["label"], **s, "failures": failures(s)})
    failed = [r for r in rows if r["failures"]]
    return {
        "release": release, **{k: RELEASES[release][k] for k in ("label", "note")}, "rows": rows,
        "ships": not failed,
        "decision": "Passes every field condition. Start the staged rollout." if not failed else
        "Held. Fails in: " + ", ".join(r["label"].lower() for r in failed) + ".",
    }


@cache
def field() -> dict:
    machines = []
    for m in MACHINES:
        s = score([stem(m["id"], i, m["release"]) for i in range(STEMS_PER_PLOT)])
        todo = []
        if abs(m["drift"]) > 0.02:
            todo.append("Recalibrate the stereo camera")
        if m["backlog_h"] > 24:
            todo.append(f"Data not uploaded for {m['backlog_h']} h: check the link")
        if not todo and failures(s):
            todo.append(f"Diameters off in {CONDITIONS[m['condition']]['label'].lower()}")
        machines.append({**m, "condition_label": CONDITIONS[m["condition"]]["label"], **s, "todo": todo})
    return {"machines": machines, "gate": GATE, "limit_in": DIAMETER_LIMIT_IN, "plot_stems": STEMS_PER_PLOT}


def rollout(release: str) -> dict:
    check = release_check(release)
    if not check["ships"]:
        return {"waves": [], "blocked": [], "reason": check["decision"]}
    blocked = [{"id": m["id"], "why": "; ".join(m["todo"])} for m in field()["machines"]
               if abs(m["drift"]) > 0.02 or m["backlog_h"] > 24]
    held = {b["id"] for b in blocked}
    ready = [m["id"] for m in MACHINES if m["id"] not in held]
    waves = [("Week 1: one machine, crew on site", ready[:1]), ("Week 2: three more, on three units", ready[1:4]),
             ("Week 3: the rest", ready[4:])]
    return {"waves": [{"name": n, "machines": w} for n, w in waves], "blocked": blocked, "reason": ""}
