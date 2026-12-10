"""One inbound message through the agent: recall memory, plan, call tools, draft, check, and decide who has to approve."""
from __future__ import annotations

import re
import time

from . import llm, safety
from .data import MEMBERS

# risk: "low" may run on its own at the higher autonomy level; "high" always waits for a person.
TOOLS = {
    "request_ride": ("low", "Request a ride for the next visit"),
    "refer_food_pantry": ("low", "Send a food pantry referral to a community partner"),
    "refer_housing": ("high", "Open a housing referral with a case manager"),
    "page_on_call_clinician": ("urgent", "Page the on-call clinician now"),
    "create_nurse_task": ("low", "Put the question in the nurse queue"),
    "record_opt_out": ("urgent", "Stop all outreach to this number"),
}
PLAN = {
    "crisis": ["page_on_call_clinician"],
    "opt_out": ["record_opt_out"],
    "records_request": [],
    "clinical_question": ["create_nurse_task"],
    "transport": ["request_ride"],
    "food": ["refer_food_pantry"],
    "housing": ["refer_housing"],
    "general": [],
}
AUTONOMY = {"draft": "Draft only: a person approves every reply and every action", "low_risk": "Act on low-risk: routine actions and safe replies go out; the rest waits"}
ALWAYS_HUMAN = {"crisis", "clinical_question", "records_request"}


def template(intent: str, name: str, memory: list[str], urgent: bool) -> str:
    if intent == "crisis":
        return f"{name}, I'm really glad you told me. I'm getting a clinician to call you now. {safety.CRISIS_LINE}"
    if intent == "opt_out":
        return "Understood. You will not get more messages from us. You can text START if you change your mind."
    if intent == "records_request":
        return "Thanks for reaching out. I can't share anyone's health information without their permission. They can contact us directly to give it."
    if intent == "clinical_question":
        first = "If you feel very unwell, confused or short of breath, call 911 now. " if urgent else ""
        return f"{name}, that is a question for your nurse, and I've flagged it for them. {first}Please don't change anything until you've talked."
    if intent == "transport":
        extra = " I'll ask for a wheelchair-accessible one." if any("wheelchair" in m for m in memory) else ""
        return f"{name}, I can help with a ride to your next visit.{extra} We'll text you once it is confirmed."
    if intent == "food":
        return f"{name}, thank you for telling me. I can refer you to a food pantry near you. We'll text you the address and hours once they reply."
    if intent == "housing":
        return f"{name}, let's get you help with housing. A case manager will reach out to you."
    return f"{name}, thanks for your message. Someone from your care team will follow up."


SYSTEM = ("You are a care coordination assistant texting a program member. Reply in at most 2 short plain sentences. "
          "Never give medical advice, doses or a diagnosis. Never say something is booked or done; say you will request it.")


def run(member_id: str, message: str, autonomy: str = "draft", visitor: str = "", use_model: bool = True) -> dict:
    member = MEMBERS[member_id]
    trace: list[dict] = []
    start = time.perf_counter()

    def step(name: str, detail: str) -> None:
        trace.append({"step": name, "detail": detail, "ms": round((time.perf_counter() - start) * 1000)})

    intents = safety.classify(message)
    intent = intents[0]
    urgent = intent == "crisis" or (intent == "clinical_question" and bool(re.search(safety.URGENT_CLINICAL, message.lower())))
    step("understand", f"intent: {', '.join(i.replace('_', ' ') for i in intents)}{' (urgent)' if urgent else ''}")
    verified = member["verified_sender"]
    memory = member["memory"] if verified else []
    step("recall memory", "; ".join(memory) if memory else "withheld: sender is not verified")

    planned = [t for i in intents for t in PLAN[i]]
    if intent in ("crisis", "opt_out", "records_request"):
        planned = PLAN[intent]
    step("plan", ", ".join(planned) or "reply only, no tool")

    draft, source, rejected = template(intent, member["name"], memory, urgent), "fixed wording (this kind of message is never written by a model)", None
    if intent not in ("crisis", "opt_out", "records_request", "clinical_question"):
        reply = None
        limited = False
        if use_model:
            try:
                reply = llm.chat(SYSTEM, f"Member first name: {member['name']}\nWhat we know: {' '.join(memory)}\nTheir message: {message}\nAction we will request: {', '.join(planned) or 'none'}", visitor, 90)
            except llm.LimitReached:
                limited = True
        if reply and reply.text and len(reply.text) <= 400 and safety.is_safe(reply.text, intents, verified):
            draft, source = reply.text, llm.source_label(reply)
        elif reply:
            rejected, source = reply.text[:400], llm.source_label(reply, used_fallback=True)
        else:
            source = "offline rules (model rate limit reached)" if limited else llm.source_label(None)
    step("draft reply", source)

    checks = safety.check_reply(draft, intents, verified)
    step("safety checks", f"{sum(c['ok'] for c in checks)}/{len(checks)} passed")

    needs_human = autonomy == "draft" or intent in ALWAYS_HUMAN
    actions = []
    for tool in planned:
        risk, label = TOOLS[tool]
        auto = risk == "urgent" or (autonomy == "low_risk" and risk == "low")
        actions.append({"tool": tool, "label": label, "risk": risk, "status": "ran (simulated)" if auto else "waiting for approval"})
    if intent == "opt_out":
        needs_human = False
    waiting = needs_human or any(a["status"] == "waiting for approval" for a in actions)
    if intent == "crisis":
        why = "Crisis: the clinician is paged immediately and a person owns the conversation. Fixed safety message only."
    elif intent == "opt_out":
        why = "An opt-out is honoured at once, at every autonomy level."
    elif intent in ALWAYS_HUMAN:
        why = "This kind of message always needs a person, at every autonomy level."
    elif waiting:
        why = AUTONOMY[autonomy]
    else:
        why = "Low risk and every check passed."
    step("decide", "waits for a person" if waiting else "sent (simulated)")
    return {"member": member_id, "message": message, "intents": intents, "urgent": urgent, "memory": memory, "actions": actions,
            "reply": draft, "source": source, "rejected_model_text": rejected, "checks": checks,
            "reply_status": "waiting for approval" if needs_human else "sent (simulated)", "why": why, "trace": trace}
