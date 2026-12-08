from __future__ import annotations

import sqlite3

from . import guard, llm, plan, rules
from .semantic import METRICS


def answer(db: sqlite3.Connection, question: str, use_model: bool = True, visitor: str = "") -> dict:
    out: dict = {"question": question, "status": "answered", "model": {"ran": False, "tier": "", "label": "", "agrees": None}}
    blocked = guard.check(question)
    if blocked:
        out.update(status="refused", reason=blocked[1], refusal=blocked[0])
        out["model"]["label"] = "no model call was made for this question"
        return out
    rule_plan = rules.to_plan(question)
    chosen, source = rule_plan, "rules"
    if use_model:
        reply = llm.plan_from_model(question, visitor)
        out["model"].update(tier=reply.tier, label=reply.label)
        if reply.plan is not None:
            ok, why = plan.validate(reply.plan)
            out["model"]["ran"] = True
            if ok is None:
                out["model"]["label"] += f" Model plan rejected ({why}); rule-based plan used."
            else:
                rule_valid = plan.validate(rule_plan)[0] if rule_plan else None
                out["model"]["agrees"] = None if rule_valid is None else rule_valid == ok
                out["model"]["plan"] = ok
                if rule_valid is None or rule_valid == ok:
                    chosen, source = ok, "model"
                else:
                    out["model"]["label"] += " The model's plan differs from the tested rules plan, so the rules plan ran."
    if chosen is None:
        out.update(status="abstained", reason="no metric in the semantic layer matches this question", available=list(METRICS))
        return out
    valid, why = plan.validate(chosen)
    if valid is None:
        out.update(status="abstained", reason=why, available=list(METRICS))
        return out
    result = plan.run(db, valid)
    out.update(plan=valid, plan_source=source, **result)
    out["rows"] = [{"label": r["label"], "value": r["value"], "text": plan.fmt(r["value"], result["kind"])} for r in result["rows"]]
    return out
