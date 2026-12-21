"""Breaking-change check on the API's own published schemas (the OpenAPI components)."""

import copy

from socapi.data import CHANGES, CONSUMERS

REQUEST_MODELS = {"BulkCloseRequest", "CaseRequest"}


def snapshot(openapi: dict) -> dict:
    out = {}
    for name, s in openapi["components"]["schemas"].items():
        if name in {"Alert", "BulkCloseRequest", "CaseRequest", "Case", "BulkCloseResult"}:
            props = {k: v.get("type", "any") for k, v in s.get("properties", {}).items()}
            out[name] = {"properties": props, "required": sorted(s.get("required", []))}
    return out


def apply_change(base: dict, change: dict) -> dict:
    new = copy.deepcopy(base)
    m = new[change["model"]]
    op, f = change["op"], change["field"]
    if op == "add_optional":
        m["properties"][f] = change["type"]
    elif op == "add_required":
        m["properties"][f] = change["type"]
        m["required"] = sorted({*m["required"], f})
    elif op == "rename":
        m["properties"][change["to"]] = m["properties"].pop(f)
        m["required"] = sorted(change["to"] if x == f else x for x in m["required"])
    elif op == "retype":
        m["properties"][f] = change["type"]
    return new


def diff(old: dict, new: dict) -> list[dict]:
    out = []
    for model, o in old.items():
        n = new.get(model, {"properties": {}, "required": []})
        for f, t in o["properties"].items():
            if f not in n["properties"]:
                out.append({"model": model, "field": f, "kind": "breaking", "why": "field removed: existing clients read it"})
            elif n["properties"][f] != t:
                out.append({"model": model, "field": f, "kind": "breaking", "why": f"type changed from {t} to {n['properties'][f]}"})
        for f in n["properties"]:
            if f in o["properties"]:
                continue
            if model in REQUEST_MODELS and f in n["required"]:
                out.append({"model": model, "field": f, "kind": "breaking", "whole_model": True,
                            "why": "new required request field: old callers get 422"})
            else:
                out.append({"model": model, "field": f, "kind": "safe", "why": "new optional or response-only field"})
    return out


def check(base: dict, change_id: str) -> dict:
    change = next(c for c in CHANGES if c["id"] == change_id)
    findings = diff(base, apply_change(base, change))
    breaking = [f for f in findings if f["kind"] == "breaking"]
    hit = {(f["model"], f["field"]) for f in breaking}
    whole = {f["model"] for f in breaking if f.get("whole_model")}
    affected = sorted(c for c, uses in CONSUMERS.items() if any(m in whole or (m, f) in hit for m, fs in uses.items() for f in fs))
    return {"change": change, "findings": findings, "breaking": bool(breaking), "affected": affected,
            "verdict": "needs a new API version and a migration note" if breaking else "safe to ship in the current version"}
