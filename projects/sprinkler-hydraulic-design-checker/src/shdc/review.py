"""Fix search (deterministic) and review wording (model, number-checked)."""

import re

from . import llm
from .generate import SIZES
from .hydraulics import MAX_VELOCITY, solve
from .model import HAZARDS, Design, Network


def fix_search(net: Network, design: Design, max_steps: int = 12) -> dict:
    cur = net.model_copy(deep=True)
    before = solve(cur, design)
    res, steps = before, []
    while not res["ok"] and len(steps) < max_steps:
        failing = {c["id"] for c in res["checks"] if c["status"] == "fail"} - {"coverage"}
        if not failing:
            break
        fast = [p for p in res["pipes"] if p["velocity"] > MAX_VELOCITY and SIZES.index(p["size"]) < len(SIZES) - 1]
        cand = max(fast, key=lambda p: p["velocity"]) if fast else None
        if cand is None and "supply" in failing:
            loss = [p for p in res["pipes"] if SIZES.index(p["size"]) < len(SIZES) - 1]
            cand = max(loss, key=lambda p: p["friction"], default=None)
        if cand is None:
            break
        pipe = next(p for p in cur.pipes if p.id == cand["id"])
        old = pipe.size
        pipe.size = SIZES[SIZES.index(old) + 1]
        res = solve(cur, design)
        steps.append({"pipe": pipe.id, "from": old, "to": pipe.size, "required_psi": res["required_psi"], "margin_psi": res["margin_psi"],
                      "reason": f"{cand['velocity']} ft/s" if cand["velocity"] > MAX_VELOCITY else f"{cand['friction']} psi friction loss"})
    return {"network": cur, "before": before, "after": res, "steps": steps, "solved": res["ok"],
            "needs_layout_change": any(c["id"] == "coverage" and c["status"] == "fail" for c in res["checks"])}


def facts(r: dict, design: Design, steps: list[dict], solved: bool) -> list[str]:
    haz = HAZARDS[design.hazard]
    f = [f"{haz['label']}: design density {haz['density']} gpm/ft2, each head covers {design.coverage:g} ft2, so the minimum flow per head is {r['min_head_flow']} gpm.",
         f"Demand {r['demand_gpm']} gpm needs {r['required_psi']} psi at the riser; the water supply gives {r['available_psi']} psi."]
    f += [f"{c['label']}: {c['status']} ({c['detail']})" for c in r["checks"] if c["status"] != "pass"]
    f += [f"Change pipe {s['pipe']} from {s['from']} in to {s['to']} in." for s in steps]
    f.append("All checks pass after the changes." if solved else "A layout change is still needed.")
    return f


def plain_text(r: dict, design: Design, steps: list[dict], solved: bool) -> str:
    return " ".join(facts(r, design, steps, solved)[:6])


def _nums(s: str) -> set[str]:
    return {x.rstrip("0").rstrip(".") if "." in x else x for x in re.findall(r"\d+(?:\.\d+)?", s)}


def word_review(r: dict, design: Design, steps: list[dict], solved: bool, use_model: bool, visitor: str = "") -> dict:
    fl = facts(r, design, steps, solved)
    base = {"text": " ".join(fl[:6]), "source": "template from the computed facts", "notes": []}
    if not use_model:
        return base
    allowed = _nums("\n".join(fl)) | {"1", "2", "3", "4", "0"}
    try:
        reply = llm.chat("You are a sprinkler design reviewer. In at most 3 short sentences, explain the result to the designer using only these facts. Do not add numbers.",
                         "\n".join(fl), max_tokens=110, visitor=visitor)
    except llm.Unavailable as e:
        base["notes"].append(f"model not used: {e}")
        return base
    extra = _nums(reply.text) - allowed
    if extra:
        base["notes"].append(f"model answer rejected: it stated numbers not in the computed facts ({', '.join(sorted(extra))})")
        return base
    return {"text": reply.text.strip(), "source": f"model: {reply.source}; every number checked against the computed facts", "notes": []}
