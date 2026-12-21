"""Trade study: four candidate architectures scored against the customer's own weighted criteria.

Hard constraints remove a candidate before scoring. The result says which spikes would settle what the notes leave open,
and which weight change would flip the winner.
"""

from __future__ import annotations

CANDIDATES = [
    {"id": "A", "name": "Automated translation with an independent equivalence proof", "hosted": False,
     "languages": ["matlab", "c", "c++", "fortran"],
     "scores": {"verifiability": 5, "performance": 4, "schedule": 3, "deployability": 4, "certification": 5, "cost": 3}},
    {"id": "B", "name": "Customer team rewrites by hand against a regression suite", "hosted": False,
     "languages": ["matlab", "c", "c++", "fortran", "ada"],
     "scores": {"verifiability": 2, "performance": 4, "schedule": 1, "deployability": 5, "certification": 3, "cost": 2}},
    {"id": "C", "name": "Model-assisted port checked by tests only", "hosted": True,
     "languages": ["matlab", "c", "c++", "fortran", "ada"],
     "scores": {"verifiability": 2, "performance": 3, "schedule": 4, "deployability": 3, "certification": 1, "cost": 4}},
    {"id": "D", "name": "Hybrid: translate the hot kernels with proof, wrap the rest", "hosted": False,
     "languages": ["matlab", "c", "c++", "fortran"],
     "scores": {"verifiability": 4, "performance": 4, "schedule": 4, "deployability": 4, "certification": 3, "cost": 3}},
]


def _kinds(constraints: list[dict]) -> set[str]:
    return {c["kind"] for c in constraints}


def eliminated(cand: dict, constraints: list[dict]) -> str | None:
    kinds = _kinds(constraints)
    if "no hosted services" in kinds and cand["hosted"]:
        return "needs a hosted service and the environment allows none"
    if "certification evidence" in kinds and cand["scores"]["certification"] < 3:
        return "cannot produce the certification evidence the customer requires"
    if "numerical fidelity" in kinds and cand["scores"]["verifiability"] < 3:
        return "cannot show bit-exact or toleranced equivalence"
    return None


def score(cand: dict, weights: list[dict]) -> float:
    total = sum(w["weight"] for w in weights)
    return round(100 * sum(w["weight"] * cand["scores"][w["key"]] for w in weights) / (5 * total), 1)


def _ranked(weights: list[dict], constraints: list[dict]) -> list[dict]:
    live = [c for c in CANDIDATES if not eliminated(c, constraints)]
    return sorted(live, key=lambda c: (-score(c, weights), c["id"]))


def sensitivity(weights: list[dict], constraints: list[dict]) -> list[dict]:
    base = _ranked(weights, constraints)
    if len(base) < 2:
        return []
    winner = base[0]["id"]
    flips = []
    for w in weights:
        best = None
        for new in range(1, 6):
            if new == w["weight"]:
                continue
            alt = [dict(x, weight=new) if x["key"] == w["key"] else x for x in weights]
            top = _ranked(alt, constraints)[0]["id"]
            if top != winner and (best is None or abs(new - w["weight"]) < abs(best["to"] - w["weight"])):
                best = {"criterion": w["key"], "from": w["weight"], "to": new, "new_winner": top}
        if best:
            flips.append(best)
    return sorted(flips, key=lambda f: abs(f["to"] - f["from"]))


def spikes(top: list[dict], facts: dict, constraints: list[dict]) -> list[dict]:
    out: list[dict] = []
    lang = facts.get("source", {}).get("value")
    target = facts.get("target", {}).get("value")
    rt = next((c for c in constraints if c["kind"] == "hard real-time"), None)
    fid = next((c for c in constraints if c["kind"] == "numerical fidelity"), None)
    for c in top:
        if lang and lang not in c["languages"]:
            out.append({"candidate": c["id"], "question": f"Does option {c['id']} support {lang} source at all?", "days": 3,
                        "exit": f"Three representative {lang} routines go through option {c['id']}, or the gap is written down and the option dropped."})
        if not target:
            out.append({"candidate": c["id"], "question": "Which target hardware, and is its toolchain reachable from option "
                        f"{c['id']}?", "days": 2, "exit": "Target named by the customer and one kernel builds for it."})
        elif rt:
            out.append({"candidate": c["id"], "question": f"Does generated code for {target} hold {rt['value']} per frame under option {c['id']}?",
                        "days": 4, "exit": f"Measured latency on {target} for one representative kernel is below {rt['value']}."})
        if fid and c["id"] in ("A", "D"):
            out.append({"candidate": c["id"], "question": "Does the equivalence check cope with the customer's floating-point reference?", "days": 3,
                        "exit": "Check passes on a golden vector set at the stated tolerance, or the residual gap is quantified."})
    return out


def study(disc: dict) -> dict:
    facts, constraints, weights = disc["facts"], disc["constraints"], disc["weights"]
    rows = []
    for c in CANDIDATES:
        why = eliminated(c, constraints)
        lang = facts.get("source", {}).get("value")
        unproven = f"{lang} source is not a supported input: unproven until a spike passes" if lang and lang not in c["languages"] else None
        rows.append({"id": c["id"], "name": c["name"], "eliminated": why, "score": None if why else score(c, weights),
                     "unproven": unproven, "per_criterion": c["scores"]})
    ranked = _ranked(weights, constraints)
    top2 = ranked[:2]
    margin = round(score(top2[0], weights) - score(top2[1], weights), 1) if len(top2) == 2 else None
    return {"candidates": rows, "ranking": [c["id"] for c in ranked], "margin": margin, "winner": ranked[0]["id"] if ranked else None,
            "spikes": spikes(top2, facts, constraints), "sensitivity": sensitivity(weights, constraints)[:3],
            "close_call": margin is not None and margin < 5,
            "winner_unproven": bool(rows and ranked and next(r for r in rows if r["id"] == ranked[0]["id"])["unproven"])}
