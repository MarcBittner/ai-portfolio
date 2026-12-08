from __future__ import annotations

from .judge import calibration

TOLERANCE = 0.02
MIN_SUPPORT = 3
SLICE_FLOOR = 0.70


def gate(candidate: dict, baseline: dict) -> dict:
    checks, failures = [], []

    def add(name: str, ok: bool, detail: str, items: list[dict] | None = None) -> None:
        checks.append({"name": name, "pass": ok, "detail": detail})
        if not ok:
            failures.extend(items or [{"check": name, "detail": detail}])

    cal = calibration()
    add("judge_calibration", cal["ok"],
        f"judge agrees with expert labels on {cal['agreement']:.0%} of {cal['n']} sentences (kappa {cal['kappa']}); "
        f"needs {cal['min_agreement']:.0%} and {cal['min_kappa']}")

    bad = []
    for code, b in baseline["per_code"].items():
        c = candidate["per_code"][code]
        if b["support"] < MIN_SUPPORT:
            continue
        for metric in ("precision", "recall"):
            d = c[metric] - b[metric]
            if d < -TOLERANCE:
                bad.append({"code": code, "slice": b["slice"], "metric": metric, "from": b[metric], "to": c[metric]})
    add("per_code", not bad, "no code loses more than 2 points of precision or recall" if not bad else
        "; ".join(f"{x['code']} {x['metric']} {x['from']:.2f} to {x['to']:.2f} ({x['slice']})" for x in bad),
        [{"check": "per_code", **x} for x in bad])

    drops = [(s, baseline["per_slice"][s]["f1"], candidate["per_slice"][s]["f1"]) for s in baseline["per_slice"]
             if candidate["per_slice"][s]["f1"] - baseline["per_slice"][s]["f1"] < -TOLERANCE]
    add("per_slice_f1", not drops, "no slice F1 falls more than 2 points" if not drops else
        "; ".join(f"{s} F1 {a:.2f} to {b:.2f}" for s, a, b in drops),
        [{"check": "per_slice_f1", "slice": s, "from": a, "to": b} for s, a, b in drops])
    low = [(s, v["f1"]) for s, v in candidate["per_slice"].items() if v["f1"] < SLICE_FLOOR]
    add("slice_floor", not low, f"every slice F1 is at least {SLICE_FLOOR:.2f}" if not low else
        "; ".join(f"{s} F1 {f:.2f} is under {SLICE_FLOOR:.2f}" for s, f in low),
        [{"check": "slice_floor", "slice": s, "to": f} for s, f in low])
    exp_c, exp_b = candidate["revenue"]["compliance_exposure"], baseline["revenue"]["compliance_exposure"]
    add("compliance_floor", exp_c <= exp_b,
        f"billed-but-unsupported fees ${exp_c} against ${exp_b} in production" + ("" if exp_c <= exp_b else ": exposure rose"))

    named = sorted({f["slice"] for f in failures if f.get("slice")})
    return {"candidate": candidate["version"], "baseline": baseline["version"], "pass": all(c["pass"] for c in checks),
            "checks": checks, "failures": failures, "failing_slices": named,
            "deltas": {"f1": round(candidate["overall"]["f1"] - baseline["overall"]["f1"], 4),
                       "capture_rate": round(candidate["revenue"]["capture_rate"] - baseline["revenue"]["capture_rate"], 4),
                       "compliance_exposure": exp_c - exp_b}}
