"""Experiment read-out and the ship / iterate / hold rules."""

import math

from launch_desk import catalog


def _p_two_sided(z: float) -> float:
    return math.erfc(abs(z) / math.sqrt(2))


def readout(feature: dict) -> dict:
    c, v = feature["control"], feature["variant"]
    pc, pv = c["primary"] / c["n"], v["primary"] / v["n"]
    pooled = (c["primary"] + v["primary"]) / (c["n"] + v["n"])
    se = math.sqrt(pooled * (1 - pooled) * (1 / c["n"] + 1 / v["n"]))
    z = (pv - pc) / se if se else 0.0
    oc, ov = c["optout"] / c["n"], v["optout"] / v["n"]
    return {
        "control_rate": round(pc, 4), "variant_rate": round(pv, 4),
        "lift_points": round((pv - pc) * 100, 2), "p_value": round(_p_two_sided(z), 4),
        "optout_control": round(oc, 4), "optout_variant": round(ov, 4),
        "optout_rise_points": round((ov - oc) * 100, 2),
        "min_arm": min(c["n"], v["n"]),
    }


def feedback_share(feature: dict) -> float:
    f = feature["feedback"]
    total = sum(f.values())
    return round(f["negative"] / total, 2) if total else 0.0


def decide(feature: dict) -> dict:
    r = readout(feature)
    neg = feedback_share(feature)
    reasons, verdict = [], "ship"
    if r["min_arm"] < catalog.MIN_PER_ARM:
        verdict = "iterate"
        reasons.append(f"only {r['min_arm']} users in the smaller arm; need {catalog.MIN_PER_ARM}")
    if r["optout_rise_points"] / 100 > catalog.GUARDRAIL_MAX_RISE:
        verdict = "hold"
        reasons.append(f"opt-outs rose {r['optout_rise_points']} points, over the "
                       f"{catalog.GUARDRAIL_MAX_RISE * 100} point guardrail")
    if r["lift_points"] <= 0 or r["p_value"] >= catalog.ALPHA:
        if verdict == "ship":
            verdict = "iterate"
        reasons.append(f"lift {r['lift_points']} points is not significant (p={r['p_value']})")
    if neg >= 0.3:
        if verdict == "ship":
            verdict = "iterate"
        reasons.append(f"{round(neg * 100)}% of user feedback is negative")
    if not reasons:
        reasons.append(f"lift {r['lift_points']} points, p={r['p_value']}, guardrails held, "
                       "feedback agrees")
    missing = [label for key, label in catalog.CHECKLIST if not feature["checklist"].get(key)]
    can_launch = verdict == "ship" and not missing
    return {"id": feature["id"], "name": feature["name"], "idea": feature["idea"],
            "primary": feature["primary"], "readout": r, "negative_feedback": neg,
            "verdict": verdict, "reasons": reasons, "checklist_missing": missing,
            "can_launch": can_launch}


def rollout(feature: dict) -> list[dict]:
    d = decide(feature)
    if not d["can_launch"]:
        why = d["reasons"] if d["verdict"] != "ship" else d["checklist_missing"]
        return [{"stage": "blocked", "percent": 0, "gate": "; ".join(why)}]
    return [
        {"stage": "internal", "percent": 1, "gate": "no crash or error alerts for 24 hours"},
        {"stage": "canary", "percent": 10, "gate": "opt-outs within the guardrail for 48 hours"},
        {"stage": "half", "percent": 50, "gate": "primary metric holds its lift"},
        {"stage": "all", "percent": 100, "gate": "remove the flag in the next sprint"},
    ]
