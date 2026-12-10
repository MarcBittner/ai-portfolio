"""Feature flag + one experiment with a stated hypothesis. Assignment is a stable hash of the
visitor id, so a visitor sees the same arm on every load."""

import hashlib
import math

FLAG = {"key": "breakeven_hint", "mode": "experiment"}
MODES = ("off", "on", "experiment")
HYPOTHESIS = ("Showing the break-even utilization next to the recommendation raises the share of "
              "viewers who accept it, without lowering the share who check the downside scenario.")
SEED = {"control": {"exposed": 412, "accepted": 61, "stress_viewed": 97},
        "hint": {"exposed": 405, "accepted": 79, "stress_viewed": 101}}
LIVE = {"control": {"exposed": 0, "accepted": 0, "stress_viewed": 0},
        "hint": {"exposed": 0, "accepted": 0, "stress_viewed": 0}}
EVENTS = ("exposed", "accepted", "stress_viewed")


def arm(visitor: str) -> str:
    if FLAG["mode"] == "off":
        return "control"
    if FLAG["mode"] == "on":
        return "hint"
    h = int(hashlib.sha256(visitor.encode()).hexdigest()[:8], 16)
    return "hint" if h % 2 else "control"


def record(visitor: str, event: str) -> str:
    a = arm(visitor)
    if FLAG["mode"] == "experiment" and event in EVENTS:
        LIVE[a][event] += 1
    return a


def _z(p1: float, n1: int, p2: float, n2: int) -> float:
    p = (p1 * n1 + p2 * n2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    return (p2 - p1) / se if se else 0.0


def results() -> dict:
    arms = {}
    for a in ("control", "hint"):
        t = {e: SEED[a][e] + LIVE[a][e] for e in EVENTS}
        n = t["exposed"]
        arms[a] = {**t, "live_exposed": LIVE[a]["exposed"],
                   "accept_rate": t["accepted"] / n if n else 0.0,
                   "stress_rate": t["stress_viewed"] / n if n else 0.0}
    c, h = arms["control"], arms["hint"]
    enough = min(c["exposed"], h["exposed"]) >= 100
    z = _z(c["accept_rate"], c["exposed"], h["accept_rate"], h["exposed"]) if enough else 0.0
    zg = _z(c["stress_rate"], c["exposed"], h["stress_rate"], h["exposed"]) if enough else 0.0
    if not enough:
        verdict = "Not enough exposures yet (need 100 per arm)."
    elif z >= 1.96 and zg > -1.96:
        verdict = "Hypothesis supported: acceptance is up and the guardrail held."
    elif z >= 1.96:
        verdict = "Acceptance is up but the guardrail fell; do not ship as is."
    else:
        verdict = "No significant difference in acceptance yet."
    return {"flag": FLAG, "hypothesis": HYPOTHESIS, "arms": arms, "z_accept": round(z, 2),
            "z_guardrail": round(zg, 2), "verdict": verdict,
            "note": "Counts start from seeded synthetic history; your clicks add to them."}
