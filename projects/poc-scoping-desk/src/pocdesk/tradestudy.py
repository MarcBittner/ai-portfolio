"""Feasibility screen, weighted trade study and weight-sensitivity check."""
from __future__ import annotations

from .catalog import CANDIDATES, CRITERIA_LABELS

SPIKE_MARGIN = 1.5


def _margin(value: float, limit: float | None) -> float | None:
    return None if limit is None else limit / value if value else 5.0


def _score_margin(m: float | None) -> float:
    return 3.0 if m is None else max(0.0, min(5.0, 2.5 * m))


def screen(cand: dict, c: dict) -> dict:
    """Return the verdict and reasons: infeasible (hard fail), spike (within estimate error), feasible."""
    reasons, verdict = [], "feasible"
    if c["air_gapped"] and cand["needs_network"]:
        return {"verdict": "infeasible", "reasons": ["Needs a network link but the deployment is disconnected."]}
    if c["certification"] and not cand["cert_ready"]:
        verdict = "spike"
        reasons.append(f"No qualified toolchain path to {c['certification']} yet: needs a certification spike.")
    for key, label, limit in (("latency_ms", "latency", c["latency_ms"]), ("power_w", "power", c["power_w"])):
        if limit is None:
            continue
        ratio = cand[key] / limit
        if ratio > SPIKE_MARGIN:
            return {"verdict": "infeasible", "reasons": [f"Estimated {label} {cand[key]:g} is {ratio:.1f}x the {limit:g} limit."]}
        if ratio > 1:
            verdict = "spike" if verdict != "infeasible" else verdict
            reasons.append(f"Estimated {label} {cand[key]:g} exceeds the {limit:g} limit by {int((ratio - 1) * 100)}%: only a measurement can settle it.")
    if c["unit_cost_k"] and cand["unit_cost_k"] > c["unit_cost_k"]:
        verdict = "spike" if verdict == "feasible" else verdict
        reasons.append(f"Unit cost ${cand['unit_cost_k']:g}k is above the ${c['unit_cost_k']:g}k target: needs a commercial conversation.")
    if c["weeks"] and cand["weeks"] > c["weeks"]:
        verdict = "spike" if verdict == "feasible" else verdict
        reasons.append(f"Needs about {cand['weeks']} weeks against a {int(c['weeks'])}-week window: scope a thinner proof of concept.")
    return {"verdict": verdict, "reasons": reasons or ["Meets every stated constraint on the planning estimates."]}


def scores(cand: dict, c: dict) -> dict:
    cost_margin = _margin(cand["unit_cost_k"], c["unit_cost_k"])
    sched_margin = _margin(cand["weeks"], c["weeks"])
    return {
        "latency": _score_margin(_margin(cand["latency_ms"], c["latency_ms"])),
        "power": _score_margin(_margin(cand["power_w"], c["power_w"])),
        "cost": _score_margin(cost_margin),
        "schedule": _score_margin(sched_margin),
        "assurance": float(cand["assurance"]),
    }


def _rank(rows: list[dict], weights: dict) -> list[dict]:
    total = sum(weights.values())
    for r in rows:
        r["total"] = round(sum(r["scores"][k] * weights[k] for k in weights) / total, 2)
    return sorted(rows, key=lambda r: (r["verdict"] == "infeasible", -r["total"]))


def run(constraints: dict, weights: dict) -> dict:
    rows = []
    for cand in CANDIDATES:
        s = screen(cand, constraints)
        rows.append({"id": cand["id"], "name": cand["name"], "note": cand["note"], "unknowns": cand["unknowns"],
                     "estimates": {k: cand[k] for k in ("latency_ms", "power_w", "unit_cost_k", "weeks", "assurance")},
                     "scores": scores(cand, constraints), **s})
    ranked = _rank(rows, weights)
    live = [r for r in ranked if r["verdict"] != "infeasible"]
    if not live:
        raise ValueError("Every candidate fails a hard constraint: the constraints, or the candidate list, need to change before a proof of concept makes sense.")
    flips = []
    for crit in weights:
        for delta in (-2, 2):
            w = dict(weights)
            w[crit] = max(1, min(8, w[crit] + delta))
            trial = _rank([dict(r) for r in rows], w)
            top = next(r for r in trial if r["verdict"] != "infeasible")
            if top["id"] != live[0]["id"]:
                flips.append({"criterion": CRITERIA_LABELS[crit], "change": f"{'+' if delta > 0 else ''}{delta}", "winner": top["name"]})
    return {"ranked": ranked, "recommended": live[0]["id"], "weights": weights, "labels": CRITERIA_LABELS,
            "robust": not flips, "flips": flips}
