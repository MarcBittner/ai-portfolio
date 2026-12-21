from __future__ import annotations

from .scope import get_request

STAGES = ["design", "build", "deliver", "iterate"]


def _issue(code: str, message: str) -> dict:
    return {"code": code, "message": message}


def gate(project: dict, to_stage: str) -> list[dict]:
    req = get_request(project["request"])
    if req is None or to_stage not in STAGES:
        return [_issue("unknown", "Unknown request or stage.")]
    out = []
    if to_stage == "build":
        if not project["owner"].strip():
            out.append(_issue("owner", "A project needs one named owner before build starts."))
        if not project["design_reviewed"]:
            out.append(_issue("design", "The design has not been reviewed with product and design."))
        if not project["rollback"]:
            out.append(_issue("rollback", "No rollback plan is written down."))
    if to_stage == "deliver":
        v1 = [p["name"] for p in req["pieces"] if p["need"]]
        todo = [n for n in v1 if n not in project["done"]]
        if todo:
            out.append(_issue("unbuilt", f"{len(todo)} v1 piece(s) not built: {todo[0]}" + (" and more." if len(todo) > 1 else ".")))
        if not project["tests_pass"]:
            out.append(_issue("tests", "The tests for this change are not passing."))
        if not project["flag"]:
            out.append(_issue("flag", "The change is not behind a feature flag, so it cannot be rolled out in steps or switched off."))
    if to_stage == "iterate" and project["rollout_pct"] <= 0:
        out.append(_issue("rollout", "Nothing is live yet: start the staged rollout first."))
    return out


def advance(project: dict) -> dict:
    i = STAGES.index(project["stage"])
    if i == len(STAGES) - 1:
        return {"stage": project["stage"], "advanced": False, "issues": [_issue("last", "Already in iterate.")]}
    nxt = STAGES[i + 1]
    issues = gate(project, nxt)
    return {"stage": project["stage"] if issues else nxt, "advanced": not issues, "issues": issues, "next": nxt}


def decide(project: dict) -> dict:
    req = get_request(project["request"])
    obs = project.get("observed")
    if req is None or not obs:
        return {"decision": "wait", "reason": "No numbers observed yet.", "next_piece": None}
    m, g = req["metric"], req["guardrail"]
    if obs["guardrail"] > g["limit"]:
        return {"decision": "roll back", "reason": f"{g['name']} is {obs['guardrail']}, past the limit of {g['limit']}. Switch the flag off, then find out why.",
                "next_piece": None, "progress": None}
    span = m["target"] - m["baseline"]
    progress = round((obs["metric"] - m["baseline"]) / span, 2)
    deferred = sorted((p for p in req["pieces"] if not p["need"] and p["name"] not in project["done"]),
                      key=lambda p: (-p["value"] / p["days"], p["name"]))
    nxt = deferred[0]["name"] if deferred else None
    if progress >= 1:
        return {"decision": "ship to everyone", "reason": f"{m['name']} reached its target and the guardrail holds.", "next_piece": nxt, "progress": progress}
    if progress >= 0.5:
        if project["rollout_pct"] < 100:
            return {"decision": "widen the rollout", "reason": "More than half the gap is closed and the guardrail holds.", "next_piece": nxt, "progress": progress}
        return {"decision": "iterate", "reason": "More than half the gap is closed at full rollout; build the next piece.", "next_piece": nxt, "progress": progress}
    return {"decision": "iterate on the design", "reason": "Under half the gap is closed. Talk to users before building more.", "next_piece": nxt, "progress": progress}


def board() -> list[dict]:
    from .data import BOARD
    rows = []
    for p in BOARD:
        i = STAGES.index(p["stage"])
        nxt = STAGES[i + 1] if i + 1 < len(STAGES) else None
        rows.append({**p, "blockers": gate(p, nxt) if nxt else [], "decision": decide(p) if p["observed"] else None,
                     "metric_name": get_request(p["request"])["metric"]["name"]})
    return rows
