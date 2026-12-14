from __future__ import annotations

from . import extract, llm, plan
from .data import INTAKE


def triage_backlog() -> dict:
    ext = {it["id"]: extract.by_rules(it["text"]) for it in INTAKE}
    return plan.build(INTAKE, ext)


def read_report(text: str, site: str, use_model: bool, visitor: str = "") -> dict:
    rules = extract.by_rules(text)
    fields, source = rules, "rules"
    m = {"ran": False, "tier": "offline", "label": "model not used", "agrees": None, "rejected": False}
    if use_model:
        r = llm.fields_from_model(text, visitor)
        m.update(ran=r.fields is not None, tier=r.tier, label=r.label)
        if r.fields is not None:
            ok = extract.validate(r.fields)
            if ok is None:
                m["rejected"] = True
                m["label"] += " | its fields failed validation, the rules were used"
            else:
                m["agrees"] = ok["loss"] == rules["loss"]
                fields, source = ok, "model"
    item = {"id": "R-new", "site": site, "text": text}
    out = plan.build([item], {"R-new": fields})
    row = (out["ranked"] or out["other"])[0]
    return {"fields": fields, "source": source, "model": m, "result": row}
