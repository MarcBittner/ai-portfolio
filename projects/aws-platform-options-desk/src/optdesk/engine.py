"""Options analysis: weighted scores, knockouts, sensitivity of the winner, decision record, radar gates."""

from __future__ import annotations

from .data import STAGES

SCALE_MAX = 5
STEP = 0.01
ROBUST_SHIFT = 0.15


class InputError(ValueError):
    pass


def validate(decision: dict) -> None:
    crit = decision.get("criteria") or []
    opts = decision.get("options") or []
    if len(crit) < 2 or len(opts) < 2:
        raise InputError("need at least two criteria and two options")
    ids = [c.get("id") for c in crit]
    if len(set(ids)) != len(ids) or not all(ids):
        raise InputError("criteria need unique ids")
    for o in opts:
        for cid in ids:
            s = (o.get("scores") or {}).get(cid)
            if not isinstance(s, int | float) or isinstance(s, bool) or not 1 <= s <= SCALE_MAX:
                raise InputError(f"option {o.get('id')!r}: score for {cid!r} must be 1 to {SCALE_MAX}")


def normalise(criteria: list[dict], overrides: dict | None = None) -> dict[str, float]:
    raw = {c["id"]: float((overrides or {}).get(c["id"], c.get("weight", 0))) for c in criteria}
    if any(v < 0 for v in raw.values()):
        raise InputError("weights cannot be negative")
    total = sum(raw.values())
    if total <= 0:
        raise InputError("weights must not all be zero")
    return {k: v / total for k, v in raw.items()}


def _totals(options: list[dict], w: dict[str, float]) -> dict[str, float]:
    return {o["id"]: sum(w[c] * o["scores"][c] for c in w) / SCALE_MAX * 100 for o in options}


def _winner(options: list[dict], w: dict[str, float]) -> str:
    t = _totals([o for o in options if not o.get("knockouts")], w)
    return max(t, key=lambda k: (round(t[k], 9), k))


def _shifted(w: dict[str, float], cid: str, value: float) -> dict[str, float]:
    rest = 1 - w[cid]
    out = {k: (v / rest * (1 - value) if rest else (1 - value) / (len(w) - 1)) for k, v in w.items()}
    out[cid] = value
    return out


def sensitivity(options: list[dict], w: dict[str, float]) -> list[dict]:
    base = _winner(options, w)
    flips = []
    for cid, cur in w.items():
        best = None
        for direction in (1, -1):
            v = cur
            while 0 <= v <= 1:
                v = round(v + direction * STEP, 4)
                if not 0 <= v <= 1:
                    break
                if _winner(options, _shifted(w, cid, v)) != base:
                    cand = {"criterion": cid, "at_weight": round(v * 100), "shift": round(abs(v - cur) * 100),
                            "new_winner": _winner(options, _shifted(w, cid, v))}
                    if best is None or cand["shift"] < best["shift"]:
                        best = cand
                    break
        if best:
            flips.append(best)
    return sorted(flips, key=lambda f: f["shift"])


def analyze(decision: dict, overrides: dict | None = None) -> dict:
    validate(decision)
    w = normalise(decision["criteria"], overrides)
    opts = decision["options"]
    totals = _totals(opts, w)
    ranked = sorted(opts, key=lambda o: (bool(o.get("knockouts")), -round(totals[o["id"]], 9), o["id"]))
    rows = []
    cmap = {c["id"]: c for c in decision["criteria"]}
    for o in ranked:
        parts = [{"criterion": c, "name": cmap[c]["name"], "score": o["scores"][c], "weighted": round(w[c] * o["scores"][c] / SCALE_MAX * 100, 1),
                  "note": (o.get("notes") or {}).get(c, "")} for c in w]
        rows.append({"id": o["id"], "name": o["name"], "total": round(totals[o["id"]], 1), "knockouts": o.get("knockouts", []),
                     "eligible": not o.get("knockouts"), "parts": parts})
    elig = [r for r in rows if r["eligible"]]
    if not elig:
        raise InputError("every option fails a constraint")
    flips = sensitivity(opts, w) if len(elig) > 1 else []
    nearest = flips[0] if flips else None
    robust = nearest is None or nearest["shift"] >= ROBUST_SHIFT * 100
    return {
        "id": decision.get("id", "custom"), "title": decision.get("title", ""), "context": decision.get("context", ""),
        "weights": {k: round(v * 100, 1) for k, v in w.items()}, "options": rows,
        "recommendation": elig[0]["id"], "margin": round(elig[0]["total"] - (elig[1]["total"] if len(elig) > 1 else 0), 1),
        "flips": flips, "robust": robust,
        "constraints": decision.get("constraints", []),
    }


def decision_record(decision: dict, result: dict) -> str:
    names = {o["id"]: o["name"] for o in result["options"]}
    cnames = {c["id"]: c["name"] for c in decision["criteria"]}
    top = result["options"][0]
    lines = [f"# Decision record: {result['title']}", "", "## Context", result["context"], "", "## Constraints"]
    lines += [f"- {c['text']}" for c in result["constraints"]] or ["- none stated"]
    lines += ["", "## Criteria and weights"] + [f"- {cnames[k]}: {v}%" for k, v in result["weights"].items()]
    lines += ["", "## Options"]
    for o in result["options"]:
        tag = f"excluded, fails {', '.join(o['knockouts'])}" if o["knockouts"] else f"{o['total']} of 100"
        lines.append(f"- {o['name']}: {tag}")
    lines += ["", "## Recommendation", f"{top['name']} ({top['total']} of 100, ahead by {result['margin']} points)."]
    if result["flips"]:
        f = result["flips"][0]
        lines += ["", "## What would change it",
                  f"If the weight on \"{cnames[f['criterion']]}\" moved by {f['shift']} points (to {f['at_weight']}%), "
                  f"\"{names[f['new_winner']]}\" would come first."]
        lines.append("The ranking is stable under normal disagreement." if result["robust"] else "The ranking is sensitive: agree the weights before committing.")
    else:
        lines += ["", "## What would change it", "No weight change flips the ranking."]
    lines += ["", "## Status", "Proposed. Needs the owning architect's sign-off."]
    return "\n".join(lines) + "\n"


def advance(item: dict) -> dict:
    stage = item["stage"]
    if stage not in STAGES:
        raise InputError("unknown stage")
    if stage == STAGES[-1]:
        return {"ok": False, "to": stage, "blockers": ["already at the last stage"]}
    to = STAGES[STAGES.index(stage) + 1]
    blockers = []
    if to == "trial":
        for key, label in (("owner", "a named owner"), ("pilot_scope", "a bounded pilot scope"), ("exit_criterion", "a measurable exit criterion")):
            if not str(item.get(key, "")).strip():
                blockers.append(f"needs {label}")
    if to == "adopt":
        if len(item.get("evidence", [])) < 2:
            blockers.append("needs at least two pieces of pilot evidence")
        if item.get("security_review") != "passed":
            blockers.append("needs a passed security review")
        if not str(item.get("exit_criterion", "")).strip():
            blockers.append("needs a measurable exit criterion")
    return {"ok": not blockers, "to": to, "blockers": blockers}
