from __future__ import annotations

from . import events, llm, profile, scope

SEV = {"error": 0, "warn": 1}


def run(notes: str, evts: list[dict], order_totals: dict[str, int], use_model: bool = True, visitor: str = "") -> dict:
    prof = profile.from_rules(notes)
    model = {"ran": False, "tier": "offline", "label": "model not used: rule-based result only"}
    if use_model:
        if any(prof[k]["value"] == "unknown" for k in ("platform", "capture")):
            answer, reply = llm.extract(notes, visitor)
            model = {"ran": reply.ok, "tier": reply.tier, "label": reply.label}
            prof = profile.merge_model(prof, notes, answer)
        else:
            model = {"ran": False, "tier": "offline", "label": "rules read every field: no model needed"}
    findings = sorted(events.replay(evts, prof["gateway"]["value"], order_totals), key=lambda f: SEV[f["severity"]])
    unknown = profile.unknown_fields(prof)
    return {"profile": prof, "model": model, "findings": findings, "plan": scope.build(prof, findings, unknown)}


def facts(result: dict) -> dict:
    p, plan, fs = result["profile"], result["plan"], result["findings"]
    return {"platform": p["platform"]["value"], "gateway": p["gateway"]["value"], "days": plan["days"],
            "errors": plan["errors"], "warnings": plan["warnings"], "questions": len(plan["questions"]),
            "top_finding": fs[0]["code"] if fs else ""}
