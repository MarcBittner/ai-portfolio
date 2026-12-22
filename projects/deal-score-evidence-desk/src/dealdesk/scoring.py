"""The four deal agents and the layer that combines them."""

import math
import re

from . import hygiene, reader

WEIGHTS = {"hygiene": 0.2, "qualification": 0.35, "conversation": 0.2, "technical": 0.25}
# Logistic fit (score, stage) -> chance of closing; refitted by the backtest.
CALIBRATION = (-5.0, 0.08, 0.1)

TECH_RISKS = [
    ("air_gap", "Air-gapped install not yet proven", r"air[- ]?gap", 20),
    ("integration", "Integration the buyer doubts", r"\b(integration|connector)\b.*\b(worr|fail|missing|unproven)", 25),
    ("migration", "Large VM migration with no dry run", r"\b\d{3,} (vms|virtual machines)\b", 15),
    ("gpu", "GPU scheduling requirement unproven", r"\bgpu\b.*\b(not|haven't|unproven|worr)", 20),
    ("skills", "Buyer team lacks Kubernetes skills", r"\b(new to kubernetes|nobody (here )?knows)\b", 15),
]


def qualification(deal, evidence):
    elements = []
    for key, (label, field, _) in reader.ELEMENTS.items():
        ev = evidence.get(key)
        status = "confirmed" if ev else "claimed by rep" if deal.get(field) else "missing"
        elements.append({"key": key, "label": label, "status": status, "evidence": ev})
    points = sum({"confirmed": 1.0, "claimed by rep": 0.35, "missing": 0.0}[e["status"]] for e in elements)
    return {"score": round(100 * points / len(elements)), "elements": elements}


def conversation(deal):
    signals = []
    score = 70
    for call in deal["calls"]:
        for ln in call["lines"]:
            if ln["side"] != "buyer":
                continue
            for label, cue in reader.NEGATIVE:
                if re.search(cue, ln["text"], re.IGNORECASE):
                    signals.append({"label": label, "points": -20, "quote": ln["text"], "who": ln["who"]})
    idle = deal["days_since_activity"]
    if idle > 21:
        signals.append({"label": f"No buyer activity for {idle} days", "points": -30, "quote": None, "who": None})
    total = sum(len(c["lines"]) for c in deal["calls"])
    share = len(reader.buyer_lines(deal)) / total if total else 0
    if share >= 0.55:
        signals.append({"label": "Buyer does most of the talking", "points": 20, "quote": None, "who": None})
    elif share < 0.4:
        signals.append({"label": "Seller does most of the talking", "points": -15, "quote": None, "who": None})
    score += sum(s["points"] for s in signals)
    return {"score": max(0, min(100, score)), "signals": signals}


def technical(deal):
    risks = []
    for key, label, cue, points in TECH_RISKS:
        for call in deal["calls"]:
            hit = next((ln for ln in call["lines"] if ln["side"] == "buyer" and re.search(cue, ln["text"], re.IGNORECASE)), None)
            if hit:
                risks.append({"key": key, "label": label, "points": points, "quote": hit["text"], "who": hit["who"]})
                break
    if deal["stage"] >= 4 and not deal.get("poc_passed"):
        risks.append({"key": "poc", "label": "Past validation with no passed proof of concept", "points": 25,
                      "quote": None, "who": None})
    return {"score": max(0, 100 - sum(r["points"] for r in risks)), "risks": risks}


def probability(score, stage, calibration=CALIBRATION):
    a, b, c = calibration
    return 1 / (1 + math.exp(-(a + b * score + c * stage)))


def combine(parts, weights):
    return round(sum(parts[k]["score"] * w for k, w in weights.items()) / sum(weights.values()))


def score_deal(deal, weights=None, calibration=CALIBRATION, ask=None):
    weights = weights or WEIGHTS
    evidence, read_by = reader.read(deal, ask)
    parts = {"hygiene": hygiene.run(deal), "qualification": qualification(deal, evidence),
             "conversation": conversation(deal), "technical": technical(deal)}
    score = combine(parts, weights)
    p = probability(score, deal["stage"], calibration)
    return {"score": score, "probability": round(p, 2), "risk_adjusted_iacv": round(deal["iacv"] * p),
            "read_by": read_by, "parts": parts, "weights": weights, "reason": reason(parts)}


def reason(parts):
    missing = [e["label"] for e in parts["qualification"]["elements"] if e["status"] != "confirmed"]
    bad = [s["label"] for s in parts["conversation"]["signals"] if s["points"] < 0]
    bad += [r["label"] for r in parts["technical"]["risks"]]
    text = f"{len(parts['hygiene']['failed'])} of {parts['hygiene']['due']} hygiene checks fail."
    if missing:
        text += " No buyer evidence for: " + ", ".join(missing[:4]) + ("." if len(missing) <= 4 else " and more.")
    if bad:
        text += " Risks: " + "; ".join(dict.fromkeys(bad)) + "."
    return text
