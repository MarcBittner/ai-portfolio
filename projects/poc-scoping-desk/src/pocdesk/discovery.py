"""Turn free-text customer discovery notes into constraints, decision criteria and open questions."""
from __future__ import annotations

import re

CRITERIA = {
    "latency": r"latenc|real-?time|\bms\b|each frame|each image|per frame|throughput",
    "power": r"\bwatt|\d\s*w\b|thermal|power|battery|size, weight",
    "cost": r"unit cost|budget|\bcost|bill of materials|\bbom\b",
    "schedule": r"\bweeks?\b|schedule|demo date|deadline|delivery",
    "assurance": r"certif|do-178|do-254|misra|traceab|verif|audit|prove|evidence",
}
PRIORITY_WORDS = r"must|critical|hard requirement|non-negotiable|cannot|required"


class DiscoveryError(ValueError):
    pass


def _num(pattern: str, text: str) -> float | None:
    m = re.search(pattern, text, re.I)
    return float(m.group(1)) if m else None


def parse(notes: str) -> dict:
    text = " ".join(notes.split())
    if len(text) < 40:
        raise DiscoveryError("Discovery notes are too short to scope anything: capture the mission, the hard limits and who decides.")
    constraints: dict = {
        "latency_ms": _num(r"(?:under|below|within|<=?|at most|max(?:imum)?)\s*(\d+(?:\.\d+)?)\s*ms", text),
        "power_w": _num(r"(?:under|below|within|<=?|at most|max(?:imum)?|budget of)\s*(\d+(?:\.\d+)?)\s*w(?:atts?)?\b", text),
        "weeks": _num(r"(\d+)\s*weeks?", text),
        "unit_cost_k": _num(r"\$\s*(\d+(?:\.\d+)?)\s*k\b", text),
        "air_gapped": bool(re.search(r"air-?gapped|no cloud|offline|disconnected|no network", text, re.I)),
        "certification": (re.search(r"(DO-178C|DO-254|MISRA|ISO 26262|IEC 61508)", text, re.I) or [None])[0],
        "source_language": (re.search(r"\b(MATLAB|Simulink|Fortran|Ada|C\+\+|Python)\b", text, re.I) or [None])[0],
    }
    weights = {}
    for name, pat in CRITERIA.items():
        hits = len(re.findall(pat, text, re.I))
        weights[name] = max(1, min(5, 1 + hits))
    for sentence in re.split(r"(?<=[.;])\s+", text):
        if re.search(PRIORITY_WORDS, sentence, re.I):
            for name, pat in CRITERIA.items():
                if re.search(pat, sentence, re.I):
                    weights[name] = min(5, weights[name] + 1)
    asks = []
    if constraints["latency_ms"] is None:
        asks.append("What is the end-to-end latency budget, measured where and at which percentile?")
    if constraints["power_w"] is None:
        asks.append("What power and thermal envelope does the target hardware allow?")
    if constraints["weeks"] is None:
        asks.append("What is the decision date the proof of concept must support?")
    if constraints["certification"] is None:
        asks.append("Does the fielded system need a certification or an assurance standard, and who audits it?")
    if constraints["source_language"] is None:
        asks.append("What is the source of truth today (language, reference outputs, test vectors)?")
    if not re.search(r"decid|approv|sign-?off|sponsor|champion|program office", text, re.I):
        asks.append("Who makes the commercial decision and what evidence will they ask for?")
    mission = re.split(r"(?<=[.])\s", text)[0][:240]
    return {"mission": mission, "constraints": constraints, "weights": weights, "open_questions": asks}
