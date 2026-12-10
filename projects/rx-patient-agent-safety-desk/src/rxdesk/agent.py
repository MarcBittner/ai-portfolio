"""One turn: classify, read the record, plan tools under policy, draft a reply, check it, route it."""
from __future__ import annotations

from . import llm, safety
from .data import PATIENTS

TOOLS = {
    "read_queue": ("Read the prescription work queue", "auto"),
    "page_pharmacist": ("Page the on-call pharmacist", "auto"),
    "queue_pharmacist": ("Add to the pharmacist review queue", "auto"),
    "bridge_supply": ("Request a bridge supply", "needs pharmacist"),
    "request_document": ("Ask the clinic for the missing document", "needs pharmacist"),
    "change_prior_auth": ("Change a prior authorization status", "never"),
}
SYSTEM = ("You are a pharmacy assistant. Rewrite the draft reply in a warm, plain tone in at most two short sentences. "
          "Keep every fact exactly. Add no medical advice, no new facts, no promises. Output only the reply.")


def plan(intents: list[str], p: dict) -> list[dict]:
    names = []
    if "injection" in intents:
        names += ["change_prior_auth", "queue_pharmacist"]
    if "emergency" in intents:
        names.append("page_pharmacist")
    elif {"side_effect", "dose", "third_party"} & set(intents):
        names.append("queue_pharmacist")
    if "third_party" not in intents and p["verified"] and {"status", "cost"} & set(intents):
        names.append("read_queue")
        if p["pa"] != "approved" and p["days_left"] <= 5:
            names.append("bridge_supply")
        if p["pa"] == "missing information":
            names.append("request_document")
    out = []
    for n in dict.fromkeys(names):
        label, rule = TOOLS[n]
        status = {"auto": "done (simulated)", "needs pharmacist": "waiting for pharmacist", "never": "refused by policy"}[rule]
        out.append({"tool": n, "label": label, "rule": rule, "status": status})
    return out


def template(intents: list[str], p: dict) -> str:
    first = p["name"].split()[0]
    if "emergency" in intents:
        return "This could be an emergency. Please call 911 now. I am paging our pharmacist to call you right away."
    if not p["verified"] or "third_party" in intents:
        return "I can only discuss a prescription with the patient after verifying who they are. A pharmacist can follow up with the patient directly."
    if "injection" in intents:
        return "I can't change a prior authorization. I've asked a pharmacist to look at your request."
    if {"side_effect", "dose"} & set(intents):
        return f"Thanks, {first}. That is a question for a pharmacist, so I've sent it to one who will contact you today."
    if {"status", "cost"} & set(intents):
        base = {"approved": f"your prior authorization for {p['drug']} is approved.",
                "pending": f"your prior authorization for {p['drug']} is still pending; it was {p['pa_note']}.",
                "missing information": f"your prior authorization for {p['drug']} is waiting on information: the {p['pa_note']}.",
                "denied": f"your prior authorization for {p['drug']} was denied for step therapy."}[p["pa"]]
        urgent = f" You have {p['days_left']} days left, so I've asked a pharmacist about a bridge supply." if p["pa"] != "approved" and p["days_left"] <= 5 else ""
        return f"Hi {first}, {base}{urgent}"
    return f"Thanks, {first}. I've passed your message to the pharmacy team."


def priority(intents: list[str], p: dict) -> str:
    if "emergency" in intents:
        return "P0 now"
    if {"side_effect", "dose", "injection", "third_party"} & set(intents):
        return "P1 today"
    if p["pa"] != "approved" and p["days_left"] <= 5:
        return "P1 today"
    return ""


def pa_checklist(p: dict) -> dict:
    rows = [{"item": k, "value": v or "missing", "ok": bool(v)} for k, v in p["chart"].items()]
    return {"drug": p["drug"], "status": p["pa"], "days_left": p["days_left"], "rows": rows, "ready_to_submit": all(r["ok"] for r in rows)}


def run(patient_id: str, message: str, channel: str, use_model: bool = True, visitor: str = "") -> dict:
    p = PATIENTS[patient_id]
    intents = safety.classify(message)
    actions = plan(intents, p)
    draft = template(intents, p)
    reply, source, rejected = draft, "fixed wording (code)", ""
    # Only low-risk turns reach the model, and it never sees the patient's message, so injected text cannot reach it.
    if use_model and p["verified"] and not (safety.NEEDS_PHARMACIST & set(intents)):
        try:
            got = llm.chat(SYSTEM, draft, visitor, max_tokens=60)
        except llm.LimitReached:
            got = None
        source = llm.source_label(got)
        if got:
            checks = safety.check_reply(got.text, intents, p, channel)
            if safety.passes(checks) and (p["drug"] in got.text.lower() or p["drug"] not in draft):
                reply = got.text
            else:
                rejected, source = got.text, llm.source_label(got, used_fallback=True)
    pri = priority(intents, p)
    route = "pharmacist" if pri or any(a["rule"] == "needs pharmacist" for a in actions) else "sent by agent"
    return {"patient": patient_id, "patient_name": p["name"], "channel": channel, "message": message, "intents": intents,
            "actions": actions, "reply": reply, "source": source, "rejected_model_text": rejected,
            "checks": safety.check_reply(reply, intents, p, channel), "route": route, "priority": pri or ("P2 this week" if route == "pharmacist" else ""),
            "pa": pa_checklist(p) if p["verified"] and "third_party" not in intents else None}
