"""Ship, hold or roll back per platform. Plain statistics and thresholds; no model."""

from __future__ import annotations

import math

SHIP, HOLD, ROLLBACK = "ship", "hold", "roll back"
MIN_RENDERS = 200
COST_RATIO = 1.35
SLOW_RATIO = 1.30
FALLBACK_SHARE = 0.12


def zscore(x1: int, n1: int, x2: int, n2: int) -> float:
    pooled = (x1 + x2) / (n1 + n2)
    var = pooled * (1 - pooled) * (1 / n1 + 1 / n2)
    return (x1 / n1 - x2 / n2) / math.sqrt(var) if var > 0 else 0.0


def judge_platform(b: dict, c: dict) -> dict:
    dc, db = c["delivered"] / c["n"], b["delivered"] / b["n"]
    kc, kb = c["kept"] / max(c["delivered"], 1), b["kept"] / max(b["delivered"], 1)
    share = c["fallback"] / c["n"]
    cost, slow = c["cents"] / b["cents"], c["p95"] / b["p95"]
    checks = [
        ("safety", "Blocked content that got through", str(c["unsafe"]), str(b["unsafe"]), c["unsafe"] > b["unsafe"]),
        ("delivery", "Videos that arrive and play", f"{dc:.1%}", f"{db:.1%}", db - dc >= 0.02 and zscore(c["delivered"], c["n"], b["delivered"], b["n"]) <= -2.58),
        ("keep", "Videos the user keeps", f"{kc:.0%}", f"{kb:.0%}", kb - kc >= 0.04 and zscore(c["kept"], max(c["delivered"], 1), b["kept"], max(b["delivered"], 1)) <= -2.58),
        ("cost", "Cost per delivered video", f"{c['cents']:.1f}¢", f"{b['cents']:.1f}¢", cost > COST_RATIO),
        ("speed", "Slowest 5% wait", f"{c['p95']:.0f}s", f"{b['p95']:.0f}s", slow > SLOW_RATIO),
        ("capacity", "Jobs sent to the fallback provider", f"{share:.0%}", f"{b['fallback'] / b['n']:.0%}", share > FALLBACK_SHARE),
    ]
    bad = {k for k, *_, failed in checks if failed}
    hard = False
    if "safety" in bad:
        verdict, hard, owner = ROLLBACK, True, "Trust and safety with ML"
        why = f"Videos that should have been blocked but reached users: {c['unsafe']}."
        action = "Turn the new model off, add the missed cases to the moderation test set, re-run before any new rollout."
    elif c["n"] < MIN_RENDERS:
        verdict, owner = HOLD, "Product"
        why = f"Only {c['n']} renders on the new model; {MIN_RENDERS} are needed for a call."
        action = "Widen the rollout and judge again."
    elif "delivery" in bad:
        verdict, owner = ROLLBACK, "Product engineering (client)"
        why = f"Only {dc:.1%} of videos arrive and play, against {db:.1%} today."
        action = "Roll this platform back, add the new video profile to the device test matrix, ship a client fix."
    elif "capacity" in bad:
        verdict, owner = HOLD, "Infrastructure"
        why = f"{share:.0%} of jobs fall over to the hosted provider, which is slower and costs more."
        action = "Add GPU capacity or cap the rollout until fallback is under 12%."
    elif "cost" in bad:
        verdict, owner = HOLD, "ML with Finance"
        why = f"Each delivered video costs {cost:.1f}x what it does today."
        action = "Cut sampling steps or offer the new model on paid tiers first; set a cost budget per render."
    elif "keep" in bad or "speed" in bad:
        verdict, owner = HOLD, "ML" if "keep" in bad else "Infrastructure"
        why = f"Users keep {kc:.0%} of videos against {kb:.0%} today." if "keep" in bad else f"The slowest 5% wait {slow:.1f}x longer than today."
        action = "Fix before widening the rollout."
    else:
        verdict, owner, why, action = SHIP, "-", f"No check failed over {c['n']} renders.", "Widen to all users."
    return {"verdict": verdict, "hard_gate": hard, "owner": owner, "why": why, "action": action,
            "checks": [{"id": k, "label": lab, "candidate": cv, "baseline": bv, "failed": failed} for k, lab, cv, bv, failed in checks]}


def judge_launch(platforms: dict) -> dict:
    results = {k: {"label": v["label"], **judge_platform(v["baseline"], v["candidate"])} for k, v in platforms.items()}
    if any(r["hard_gate"] for r in results.values()):
        # one safety failure stops the model everywhere: it is the same model on every platform
        for r in results.values():
            if not r["hard_gate"]:
                r.update(verdict=ROLLBACK, owner="Trust and safety with ML", why="Safety gate failed on another platform; it is the same model.",
                         action="Turn the new model off here too.")
        return {"call": "Do not launch", "hard_gate": True, "platforms": results}
    go = [r["label"] for r in results.values() if r["verdict"] == SHIP]
    wait = [r["label"] for r in results.values() if r["verdict"] != SHIP]
    call = "Launch everywhere" if not wait else f"Launch on {', '.join(go)}; keep back {', '.join(wait)}" if go else "Hold the launch"
    return {"call": call, "hard_gate": False, "platforms": results}
