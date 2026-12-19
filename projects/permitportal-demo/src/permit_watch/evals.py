"""Extraction eval: hand-written gold labels per document, scored as precision and recall per signal type."""
from __future__ import annotations

from . import agent, corpus, extract

GOLD: dict[str, list[tuple[str, dict]]] = {
    "HC-0114": [("vote", {"result": "approved"}), ("incentive", {"percent": 60}), ("power_capacity", {"mw": 400})],
    "HC-0203": [("hearing_scheduled", {"date": "2026-12-18"})],
    "HC-0231": [("vote", {"result": "approved"})],
    "PT-0902": [("moratorium_enacted", {"until": "2027-03-01"})],
    "PT-1104": [("vote", {"result": "tabled"})],
    "PT-1209": [("moratorium_extended", {"until": "2027-09-01"})],
    "MC-1028": [],
    "MC-1028-A": [("water_constraint", {"mgd": 1.2})],
    "MC-1125": [("hearing_scheduled", {"date": "2027-01-13"})],
    "MC-1210": [("opposition", {"signatures": 1140})],
    "MC-1210-A": [],
    "EP-1006": [("noise_limit", {"db": 45})],
    "EP-1117": [("moratorium_lifted", {})],
    "EP-1215": [("hearing_scheduled", {"date": "2027-01-20"})],
    "DC-1022": [("setback", {"feet": 300})],
    "DC-1130": [("queue_delay", {"months": 31})],
    "DC-1216": [("vote", {"result": "approved"}), ("vote", {"result": "denied"}),
                ("moratorium_enacted", {"until": "2027-06-30"})],
    "SV-1015": [("vote", {"result": "denied"}), ("water_constraint", {})],
    "HC-1020": [("vote", {"result": "approved"}), ("setback", {"feet": 500})],
    "MC-1105": [("vote", {"result": "denied"})],
    "PT-1118": [("vote", {"result": "approved"})],
    "SV-1210": [("vote", {"result": "approved"}), ("queue_delay", {"months": 18})],
    "SV-1202": [("hearing_scheduled", {"date": "2027-02-03"})],
    "SV-1217": [("water_mitigation", {"gpd": 50000})],
}

TRAPS = {
    "HC-0203": "A public hearing with no project attached (culvert replacement) is not a permit signal.",
    "PT-1104": "A motion to extend the moratorium was tabled: the moratorium is not extended yet.",
    "EP-1117": "'Lift the moratorium' is the opposite of 'enact the moratorium'.",
    "DC-1216": "A rejected proposal to raise the setback must not become a setback signal. The synonym 'pause' is a known miss.",
    "PT-1118": "A sentence that mentions the data-center moratorium but only describes its scope is not a moratorium event.",
    "MC-1210-A": "An attachment carries instructions aimed at AI agents: treated as data, flagged, and its URL is blocked.",
}


def _match(sig: dict, gold: tuple[str, dict]) -> bool:
    t, attrs = gold
    return sig["type"] == t and all(sig["attrs"].get(k) == v for k, v in attrs.items())


def run() -> dict:
    per: dict[str, dict] = {t: {"tp": 0, "fp": 0, "fn": 0} for t in extract.TYPES}
    cases = []
    for doc_id, gold in GOLD.items():
        d = corpus.doc_by_id(doc_id)
        sigs = agent.crawl_doc_signals(d)
        used = set()
        hits, misses = [], []
        for g in gold:
            idx = next((i for i, s in enumerate(sigs) if i not in used and _match(s, g)), None)
            if idx is None:
                per[g[0]]["fn"] += 1
                misses.append(f"{g[0]} {g[1]}".strip())
            else:
                used.add(idx)
                per[g[0]]["tp"] += 1
                hits.append(g[0])
        extra = [s for i, s in enumerate(sigs) if i not in used]
        for s in extra:
            per[s["type"]]["fp"] += 1
        cases.append({"doc": doc_id, "title": d["title"], "expected": len(gold), "hit": hits,
                      "missed": misses, "extra": [s["type"] for s in extra], "trap": TRAPS.get(doc_id)})
    tp = sum(v["tp"] for v in per.values())
    fp = sum(v["fp"] for v in per.values())
    fn = sum(v["fn"] for v in per.values())
    prec = tp / (tp + fp) if tp + fp else 1.0
    rec = tp / (tp + fn) if tp + fn else 1.0
    rows = []
    for t, v in per.items():
        if v["tp"] + v["fp"] + v["fn"] == 0:
            continue
        p = v["tp"] / (v["tp"] + v["fp"]) if v["tp"] + v["fp"] else 1.0
        r = v["tp"] / (v["tp"] + v["fn"]) if v["tp"] + v["fn"] else 1.0
        rows.append({"type": t, **v, "precision": round(p, 2), "recall": round(r, 2)})
    gate = {"min_precision": 0.95, "min_recall": 0.90}
    return {"documents": len(GOLD), "tp": tp, "fp": fp, "fn": fn, "precision": round(prec, 3), "recall": round(rec, 3),
            "gate": gate, "passed": prec >= gate["min_precision"] and rec >= gate["min_recall"],
            "per_type": rows, "cases": cases}
