"""Plain words to a FHIR search. The model only chooses resource and filters; the tenant comes from the token."""

from __future__ import annotations

import json
import re

from . import llm
from .store import Scope

RESOURCES = ("Patient", "ExplanationOfBenefit")
PARAMS = {"Patient": {"family"}, "ExplanationOfBenefit": {"code", "patient", "date-from"}}
SYSTEM = ('Turn the question into a FHIR search. Reply with JSON only: {"resource":"Patient"|'
          '"ExplanationOfBenefit","params":{}}. Allowed params: Patient: family. ExplanationOfBenefit: '
          'code (ICD-10 prefix, diabetes=E11, hypertension=I10, asthma=J45), date-from (YYYY-MM-DD).')


def rules_plan(question: str) -> dict:
    q = question.lower()
    for word, code in (("diabet", "E11"), ("hypertens", "I10"), ("asthma", "J45")):
        if word in q:
            return {"resource": "ExplanationOfBenefit", "params": {"code": code}}
    if "claim" in q:
        return {"resource": "ExplanationOfBenefit", "params": {}}
    return {"resource": "Patient", "params": {}}


def parse_plan(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    try:
        d = json.loads(m[0]) if m else None
    except ValueError:
        return None
    if not isinstance(d, dict) or not isinstance(d.get("params", {}), dict):
        return None
    return {"resource": d.get("resource"), "params": {str(k): str(v) for k, v in d.get("params", {}).items() if v}}


def execute(scope: Scope, plan: dict) -> dict:
    resource = plan.get("resource")
    if resource not in RESOURCES:
        return {"resources": [], "refused": [f"resource {resource!r} is not searchable"], "ran": None}
    refused = [f"dropped parameter {k!r}" for k in plan["params"] if k not in PARAMS[resource]]
    params = {k: v for k, v in plan["params"].items() if k in PARAMS[resource]}
    query = "&".join(f"{k}={v}" for k, v in params.items())
    return {"resources": scope.search(resource, params), "refused": refused,
            "ran": f"GET {resource}{'?' + query if query else ''}  (tenant={scope.tenant}, from the token)"}


def ask(scope: Scope, question: str, visitor: str) -> dict:
    answer = llm.chat(SYSTEM, question[:300], visitor, 60)
    plan = parse_plan(answer["text"])
    note = answer["error"]
    source = "model"
    if not plan or plan["resource"] not in RESOURCES:
        plan, source = rules_plan(question), "keyword rules"
        note = note or "model reply was not a valid search"
    return {"plan": plan, "source": source, "tier": answer["tier"], "label": answer["label"], "note": note,
            **execute(scope, plan)}
