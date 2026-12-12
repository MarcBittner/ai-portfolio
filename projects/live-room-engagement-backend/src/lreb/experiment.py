"""Experiment cohorts and the readout a data scientist would sign off on."""

from __future__ import annotations

import hashlib
import random

from . import stats

EXPERIMENT = "welcome-room-nudge"
N_USERS = 20000
BASE = {"joined_d1": 0.30, "returned_w2": 0.18}
LIFT = {"lift": {"joined_d1": 0.04, "returned_w2": 0.015}, "aa": {"joined_d1": 0.0, "returned_w2": 0.0},
        "srm": {"joined_d1": 0.04, "returned_w2": 0.015}}
SCENARIOS = {
    "lift": "Nudge works: new users who get a first-room suggestion join and come back more",
    "aa": "No real effect: both arms get the same experience (what noise looks like)",
    "srm": "Broken logging: one client build drops exposures for the nudge arm, the readout must refuse",
}


def assign(user_id: int | str, experiment: str = EXPERIMENT) -> str:
    h = hashlib.sha256(f"{experiment}:{user_id}".encode()).digest()
    return "treatment" if h[0] & 1 else "control"


def cohort(scenario: str, n: int = N_USERS, seed: int = 11) -> list[tuple[int, str, bool, bool]]:
    rng = random.Random(f"{scenario}:{seed}")
    lift = LIFT[scenario]
    rows = []
    for uid in range(1, n + 1):
        v = assign(uid)
        if scenario == "srm" and v == "treatment" and rng.random() < 0.12:
            continue
        j = rng.random() < BASE["joined_d1"] + (lift["joined_d1"] if v == "treatment" else 0)
        r = rng.random() < (BASE["returned_w2"] + (lift["returned_w2"] if v == "treatment" else 0)) * (1.4 if j else 0.6)
        rows.append((uid, v, j, r))
    return rows


def readout(counts: dict[str, dict[str, int]]) -> dict:
    a, b = counts.get("control", {"n": 0}), counts.get("treatment", {"n": 0})
    out: dict = {"experiment": EXPERIMENT, "n_control": a["n"], "n_treatment": b["n"]}
    if not a["n"] or not b["n"]:
        return {**out, "verdict": "no data", "metrics": []}
    srm = stats.srm_p_value(a["n"], b["n"])
    out["srm_p_value"] = srm
    out["srm_ok"] = srm >= 0.001
    metrics = []
    for m in ("joined_d1", "returned_w2"):
        ka, kb = a[m], b[m]
        t = stats.two_proportion(ka, a["n"], kb, b["n"])
        metrics.append({
            "metric": m, "rate_control": ka / a["n"], "rate_treatment": kb / b["n"],
            "ci_control": stats.wilson(ka, a["n"]), "ci_treatment": stats.wilson(kb, b["n"]),
            "diff": t["diff"], "diff_ci": t["diff_ci"], "boot_ci": stats.bootstrap_diff(ka, a["n"], kb, b["n"]),
            "relative_lift": t["diff"] / (ka / a["n"]) if ka else None, "p_value": t["p_value"],
            "n_per_arm_needed": stats.n_per_arm(ka / a["n"], kb / b["n"]),
            "significant": t["p_value"] < 0.05 and (t["diff_ci"][0] > 0 or t["diff_ci"][1] < 0),
        })
    out["metrics"] = metrics
    primary = metrics[0]
    if not out["srm_ok"]:
        out["verdict"] = "do not read this result: sample ratio mismatch, assignment or logging is broken"
    elif primary["significant"] and primary["diff"] > 0:
        out["verdict"] = "ship: first-day room joins are up with the interval above zero"
    elif primary["significant"]:
        out["verdict"] = "do not ship: first-day room joins are down"
    else:
        out["verdict"] = "no detectable effect on first-day room joins"
    return out


def evaluate(sims: int = 200, n: int = 4000, seed: int = 1) -> dict:
    """False-positive rate with no effect, power with the planned lift, and whether SRM is caught."""
    rng = random.Random(seed)

    def draw(p: float, size: int) -> int:
        return sum(rng.random() < p for _ in range(size))

    def sig(p_b: float, size_b: int = n) -> bool:
        ka, kb = draw(BASE["joined_d1"], n), draw(p_b, size_b)
        return stats.two_proportion(ka, n, kb, size_b)["p_value"] < 0.05

    fp = sum(sig(BASE["joined_d1"]) for _ in range(sims)) / sims
    power = sum(sig(BASE["joined_d1"] + LIFT["lift"]["joined_d1"]) for _ in range(sims)) / sims
    srm_caught = stats.srm_p_value(n, int(n * 0.88)) < 0.001
    srm_clean = sum(stats.srm_p_value(k := draw(0.5, 2 * n), 2 * n - k) < 0.001 for _ in range(sims)) / sims
    return {
        "sims": sims, "n_per_arm": n,
        "false_positive_rate": fp, "fp_gate": 0.10, "fp_pass": fp <= 0.10,
        "power": power, "power_gate": 0.90, "power_pass": power >= 0.90,
        "srm_caught": srm_caught, "srm_false_alarm_rate": srm_clean,
        "srm_pass": srm_caught and srm_clean <= 0.01,
    }
