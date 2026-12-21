"""Promotion gate: may a prototype replace the production model?"""

from valpipe import data, model
from valpipe.pipeline import reference

LIMITS = {"overall_ppe10_drop": 1.0, "segment_ppe10_drop": 3.0, "mdape_rise": 0.3}


def evaluate(feats: list[str], train_hoods: list[str] | None = None) -> dict:
    train = [r for r in data.make(800, 1) if train_hoods is None or r["hood"] in train_hoods]
    hold = data.make(500, 2)
    cand = model.fit(train, feats)
    prod = reference()["model"]
    seg = {h: (model.metrics(prod, [r for r in hold if r["hood"] == h]),
               model.metrics(cand, [r for r in hold if r["hood"] == h])) for h in data.HOODS}
    return {"prod": model.metrics(prod, hold), "cand": model.metrics(cand, hold),
            "segments": [{"hood": h, "prod": p["ppe10"], "cand": c["ppe10"]} for h, (p, c) in seg.items()]}


def compare(feats: list[str], res: dict) -> dict:
    reasons = []
    for f in feats:
        if not model.FEATURES[f]["at_scoring"]:
            reasons.append(f"feature {f} is not known when a home is valued (leakage)")
    o = res["prod"]["ppe10"] - res["cand"]["ppe10"]
    if o > LIMITS["overall_ppe10_drop"]:
        reasons.append(f"overall within-10% rate fell {o:.1f} points")
    for s in res["segments"]:
        if s["prod"] - s["cand"] > LIMITS["segment_ppe10_drop"]:
            reasons.append(f"area {s['hood']} fell from {s['prod']}% to {s['cand']}%")
    if res["cand"]["mdape"] - res["prod"]["mdape"] > LIMITS["mdape_rise"]:
        reasons.append("median error rose")
    return {"verdict": "BLOCK" if reasons else "PROMOTE", "reasons": reasons}
