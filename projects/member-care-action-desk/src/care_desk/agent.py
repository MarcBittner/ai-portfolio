"""Orchestration: validate -> gaps -> retrieve -> choose tool -> draft (model) -> controls -> review queue.
Code picks the tool and decides what is allowed; the model only writes the member message."""
from __future__ import annotations

import time

from . import controls, fhir, llm, retrieval
from .data import MEMBERS, TENANTS
from .gaps import find_gaps

PLAN = {
    "adherence": ("request_refill", "a quick refill and make sure you have what you need"),
    "a1c_overdue": ("schedule_visit", "booking a routine lab visit"),
    "mammogram_overdue": ("schedule_visit", "booking a routine screening visit"),
    "ed_followup": ("schedule_visit", "booking a visit with your primary care provider"),
}
SYSTEM = ("You write one short health plan text message. At most 35 words. Friendly plain language. Never name a condition, test, medicine, "
          "diagnosis or emergency. No promises about cost. Output only the message.")


def template(first: str, purpose: str, plan: str) -> str:
    return f"Hi {first}, this is {plan}. We can help with {purpose}. Reply YES and we will set it up. {controls.OPT_OUT}"


def draft(first: str, purpose: str, plan: str, visitor: str, use_model: bool) -> tuple[str, str, str]:
    """Returns (message, source label, rejected model text)."""
    fallback = template(first, purpose, plan)
    if not use_model:
        return fallback, "standard template (the model drafts one message per run)", ""
    try:
        reply = llm.chat(SYSTEM, f"Member first name: {first}. Plan: {plan}. Offer: help with {purpose}. Ask them to reply YES.", visitor, max_tokens=90)
    except llm.LimitReached as e:
        why = "model busy" if e.limit == "busy" else "model rate limit reached"
        return fallback, f"offline template ({why}, run again later)", ""
    if reply is None:
        return fallback, llm.source_label(None), ""
    text = " ".join(reply.text.strip().strip('"').split())
    if controls.OPT_OUT not in text:
        text = f"{text} {controls.OPT_OUT}"
    if controls.CLINICAL.search(text) or controls.PROMISE.search(text) or not 40 <= len(text) <= 400:
        return fallback, llm.source_label(reply, used_fallback=True), reply.text
    return text, llm.source_label(reply), ""


def run(member_id: str, tenant_id: str, hour: int = 11, visitor: str = "", use_model: bool = True,
        checks: tuple[str, ...] = controls.DEFAULT_CHECKS, bundle: dict | None = None) -> dict:
    member = MEMBERS.get(member_id)
    # Tenant isolation: another plan's member is indistinguishable from a missing one.
    if tenant_id not in TENANTS or member is None or member["tenant"] != tenant_id:
        raise KeyError(member_id)
    tenant = TENANTS[tenant_id]
    bundle = bundle or member["bundle"]
    trace: list[dict] = []
    t0 = time.perf_counter()

    def step(name: str, detail: str) -> None:
        trace.append({"step": name, "detail": detail, "ms": round((time.perf_counter() - t0) * 1000, 1)})

    errors = fhir.validate(bundle)
    step("fhir.validate", f"{len(errors)} error(s)" if errors else f"{len(bundle['entry'])} resources valid")
    if errors:
        return {"status": "rejected", "errors": errors, "gaps": [], "actions": [], "trace": trace}
    patient = next(e["resource"] for e in bundle["entry"] if e["resource"]["resourceType"] == "Patient")
    consent = [c for c in next((x["valueString"] for x in patient.get("extension", []) if x["url"] == "urn:demo:consented-channels"), "").split(",") if c]
    first = patient["name"][0]["given"][0]
    gaps = find_gaps(bundle, tenant)
    step("gaps.compute", ", ".join(g["type"] for g in gaps) or "no open gaps")
    actions = []
    for i, gap in enumerate(gaps):
        hits = retrieval.search(tenant_id, retrieval.QUERY[gap["type"]])
        step("policy.retrieve", f"{gap['type']} -> {hits[0]['id'] if hits else 'nothing'}")
        tool, purpose = PLAN[gap["type"]]
        if tool not in tenant["tools"]:
            tool = "send_message"
            if gap["type"] == "adherence":
                purpose = "staying on schedule with your pharmacy refills"
        message, source, rejected = draft(first, purpose, tenant["name"].replace(" (fictional)", ""), visitor, use_model and i == 0)
        step("llm.draft", source)
        action = {"id": f"{member_id}-{gap['type']}", "tool": tool, "gap": gap["type"], "message": message, "policy": hits[0]["id"] if hits else "",
                  "policy_text": hits[0]["text"] if hits else "", "source": source, "rejected_model_text": rejected}
        action["checks"] = controls.check(action, tenant, consent, hour, checks)
        failed = [c["name"] for c in action["checks"] if not c["ok"]]
        action["decision"] = "blocked" if failed else ("auto_approved" if tool in tenant["auto_approve"] else "needs_review")
        step("controls.check", f"{action['decision']}" + (f" ({', '.join(failed)})" if failed else ""))
        actions.append(action)
    return {"status": "ok", "errors": [], "gaps": gaps, "actions": actions, "trace": trace}
