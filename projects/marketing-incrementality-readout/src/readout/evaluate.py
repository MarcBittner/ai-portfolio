"""Does the analysis recover what the generator planted? Offline, deterministic."""

from __future__ import annotations

from . import assistant, geo, mmm

GATES = {"coverage_min": 0.88, "false_positive_max": 0.12, "video_top_min": 0.85, "detect_min": 0.8,
         "numeric_guard_min": 1.0}
GEO_SEEDS = 60
MMM_SEEDS = 20


def _geo_block() -> dict:
    scn = geo.SCENARIOS["video"]
    cover = detected = fp = 0
    for s in range(GEO_SEEDS):
        r = geo.analyze(geo.make_panel(scn, 1000 + s), reps=400)
        cover += r["lift_ci"][0] <= scn["true_lift"] <= r["lift_ci"][1]
        detected += r["p_value"] < 0.05 and r["lift_ci"][0] > 0
        n = geo.analyze(geo.make_panel(scn, 5000 + s, true_lift=0.0), reps=400)
        fp += n["p_value"] < 0.05 and (n["lift_ci"][0] > 0 or n["lift_ci"][1] < 0)
    return {"coverage": cover / GEO_SEEDS, "detection_rate": detected / GEO_SEEDS, "false_positive_rate": fp / GEO_SEEDS}


def _mmm_block() -> dict:
    top = 0
    errs = {c: [] for c in mmm.TRUTH}
    for s in range(MMM_SEEDS):
        ser = mmm.make_series(100 + s)
        r = mmm.analyze(ser, boots=10)
        est = {c["channel"]: c["roas"] for c in r["channels"]}
        truth = mmm.true_roas(ser)
        top += max(est, key=est.get) == max(truth, key=truth.get)
        for c in truth:
            errs[c].append((est[c] - truth[c]) / truth[c])
    med = {c: sorted(v)[len(v) // 2] for c, v in errs.items()}
    return {"video_top_rate": top / MMM_SEEDS, "median_roas_error": med}


def _guard_block() -> dict:
    facts = "Return per $1 spent: 1.64 (range 0.67 to 2.55)\nExtra revenue: $54,321 for $360,000 spent"
    good = ["The return is 1.64 per $1, between 0.67 and 2.55.", "Extra revenue was about $54k on $360k."]
    bad = ["The return is 3.1 per $1.", "It made $90,000.", "Lift was 12%."]
    ok = sum(not assistant.unsupported(t, facts) for t in good) + sum(bool(assistant.unsupported(t, facts)) for t in bad)
    return {"cases": len(good) + len(bad), "correct": ok}


def run() -> dict:
    g, m, n = _geo_block(), _mmm_block(), _guard_block()
    checks = {
        "geo CI covers the true lift": g["coverage"] >= GATES["coverage_min"],
        "false positives on null regions": g["false_positive_rate"] <= GATES["false_positive_max"],
        "real lift detected": g["detection_rate"] >= GATES["detect_min"],
        "MMM ranks video first": m["video_top_rate"] >= GATES["video_top_min"],
        "invented numbers rejected": n["correct"] / n["cases"] >= GATES["numeric_guard_min"],
    }
    return {"geo": g, "mmm": m, "guard": n, "gates": GATES, "checks": checks, "passed": all(checks.values()),
            "geo_seeds": GEO_SEEDS, "mmm_seeds": MMM_SEEDS,
            "known_limit": "Paid search ROAS is overstated by the mix model when search spend follows demand; the geo test is the check."}
