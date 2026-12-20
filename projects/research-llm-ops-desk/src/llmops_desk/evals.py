"""Offline set of research queries with outcome labels, a regression gate, calibration of model confidence,
and an online experiment readout."""
import math

from .models import TIERS, answer, p_correct, rng_for

WORKLOADS = {
    "filing-qa": ["Which segment drove the revenue change in the latest 10-K?", "What did management say about margin guidance?"],
    "earnings-call": ["Summarise analyst pushback on capex in the call.", "Did the CFO change the buyback language?"],
    "screening": ["List issuers that cut guidance twice in four quarters.", "Which names show falling inventory turns?"],
    "entity-extract": ["Extract counterparties named in the credit agreement.", "Pull every covenant threshold from the filing."],
}


def dataset(n: int = 300) -> list[dict]:
    r = rng_for("dataset")
    names = list(WORKLOADS)
    rows = []
    for i in range(n):
        w = names[i % len(names)]
        rows.append({"id": f"q{i:03d}", "workload": w, "text": WORKLOADS[w][i % 2], "difficulty": round(r.betavariate(2, 3), 3),
                     "tokens_in": r.randint(900, 6000), "tokens_out": r.randint(150, 700)})
    return rows


CONFIGS = {
    "baseline": {"label": "Every query to the frontier model", "threshold": -1.0},
    "router-v2": {"label": "Easy queries (difficulty < 0.30) to the small model", "threshold": 0.30},
    "router-aggressive": {"label": "Most queries (difficulty < 0.85) to the small model", "threshold": 0.85},
}


def tier_for(cfg: str, difficulty: float) -> str:
    return "small" if difficulty < CONFIGS[cfg]["threshold"] else "frontier"


def cost_usd(tier: str, q: dict) -> float:
    t = TIERS[tier]
    return q["tokens_in"] / 1e6 * t.usd_per_mtok_in + q["tokens_out"] / 1e6 * t.usd_per_mtok_out


def ece(pairs: list[tuple[float, bool]], bins: int = 5) -> float:
    total = len(pairs)
    err = 0.0
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        sel = [(c, o) for c, o in pairs if lo <= c < hi or (b == bins - 1 and c == 1.0)]
        if sel:
            err += len(sel) / total * abs(sum(c for c, _ in sel) / len(sel) - sum(o for _, o in sel) / len(sel))
    return round(err, 4)


def calibration_table(pairs: list[tuple[float, bool]], bins: int = 5) -> list[dict]:
    out = []
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        sel = [(c, o) for c, o in pairs if lo <= c < hi or (b == bins - 1 and c >= lo)]
        if sel:
            out.append({"bin": f"{lo:.1f}-{hi:.1f}", "n": len(sel), "stated": round(sum(c for c, _ in sel) / len(sel), 3),
                        "actual": round(sum(o for _, o in sel) / len(sel), 3)})
    return out


def fit_calibrator(pairs: list[tuple[float, bool]], bins: int = 5):
    """Per-bin observed accuracy from the first half of the labelled set, applied to the second half."""
    table = {t["bin"]: t["actual"] for t in calibration_table(pairs, bins)}

    def apply(c: float) -> float:
        b = min(bins - 1, int(c * bins))
        return table.get(f"{b / bins:.1f}-{(b + 1) / bins:.1f}", c)

    return apply


def run(cfg: str) -> dict:
    qs = dataset()
    rows = []
    for q in qs:
        tier = tier_for(cfg, q["difficulty"])
        ok, conf = answer(tier, q["id"], q["difficulty"])
        rows.append({**q, "tier": tier, "correct": ok, "confidence": conf, "cost": cost_usd(tier, q)})
    return {"config": cfg, "rows": rows, "accuracy": sum(r["correct"] for r in rows) / len(rows),
            "cost_per_query": sum(r["cost"] for r in rows) / len(rows),
            "small_share": sum(r["tier"] == "small" for r in rows) / len(rows)}


GATE = {"max_accuracy_drop": 0.03, "max_ece": 0.10, "min_cost_saving": 0.10}


def gate(candidate: str) -> dict:
    base, cand = run("baseline"), run(candidate)
    half = len(cand["rows"]) // 2
    fit = [(r["confidence"], r["correct"]) for r in cand["rows"][:half]]
    held = [(r["confidence"], r["correct"]) for r in cand["rows"][half:]]
    cal = fit_calibrator(fit)
    held_cal = [(cal(c), o) for c, o in held]
    drop = round(base["accuracy"] - cand["accuracy"], 4)
    saving = round(1 - cand["cost_per_query"] / base["cost_per_query"], 4)
    checks = [
        {"check": "accuracy drop vs baseline", "value": drop, "limit": GATE["max_accuracy_drop"], "pass": drop <= GATE["max_accuracy_drop"]},
        {"check": "calibration error after calibration (held-out half)", "value": ece(held_cal), "limit": GATE["max_ece"], "pass": ece(held_cal) <= GATE["max_ece"]},
        {"check": "cost saving vs baseline", "value": saving, "limit": GATE["min_cost_saving"], "pass": saving >= GATE["min_cost_saving"] or candidate == "baseline"},
    ]
    by_w = {}
    for r in cand["rows"]:
        d = by_w.setdefault(r["workload"], [0, 0])
        d[0] += r["correct"]
        d[1] += 1
    return {
        "candidate": candidate, "label": CONFIGS[candidate]["label"], "queries": len(cand["rows"]),
        "baseline": {"accuracy": round(base["accuracy"], 4), "cost_per_query": round(base["cost_per_query"], 4)},
        "candidate_result": {"accuracy": round(cand["accuracy"], 4), "cost_per_query": round(cand["cost_per_query"], 4),
                             "small_share": round(cand["small_share"], 3)},
        "by_workload": {k: round(v[0] / v[1], 3) for k, v in by_w.items()},
        "calibration_raw": calibration_table(held), "ece_raw": ece(held),
        "calibration_calibrated": calibration_table(held_cal), "ece_calibrated": ece(held_cal),
        "checks": checks, "gate": "PASS" if all(c["pass"] for c in checks) else "FAIL",
    }


def online(candidate: str, sessions: int = 4000) -> dict:
    """Simulated experiment: a session counts as a success when the analyst keeps the answer."""
    qs = dataset()
    arms = {"control": [0, 0], "treatment": [0, 0]}
    for i in range(sessions):
        q = qs[i % len(qs)]
        arm = "treatment" if rng_for("arm", candidate, i).random() < 0.5 else "control"
        tier = "frontier" if arm == "control" else tier_for(candidate, q["difficulty"])
        arms[arm][1] += 1
        arms[arm][0] += rng_for("keep", candidate, i).random() < p_correct(tier, q["difficulty"]) * 0.9
    p1, p2 = arms["control"][0] / arms["control"][1], arms["treatment"][0] / arms["treatment"][1]
    pp = (arms["control"][0] + arms["treatment"][0]) / sessions
    se = math.sqrt(pp * (1 - pp) * (1 / arms["control"][1] + 1 / arms["treatment"][1])) or 1.0
    z = (p2 - p1) / se
    return {"sessions": sessions, "control_keep_rate": round(p1, 4), "treatment_keep_rate": round(p2, 4), "z": round(z, 2),
            "significant_drop": z < -1.96}
