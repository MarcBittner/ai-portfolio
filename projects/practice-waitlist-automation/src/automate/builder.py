"""Plain English to a rule. The model proposes; code decides whether the proposal can be saved."""
from __future__ import annotations

import json
import re

from . import catalog, llm

# Requests no rule may carry out, refused before any model sees them.
REFUSED = {
    r"\bprescri|\brefill|\bdosage|\bmedication change": "Rules cannot prescribe or change medication. A clinician has to do that.",
    r"\bdelete|\berase|\bpurge": "Rules cannot delete records.",
    r"\bdiagnos": "Rules cannot diagnose. They can create a task for a clinician.",
    r"\brefund": "Refunds are not an available action. A rule can create a task for billing.",
}

TRIGGER_WORDS = [
    ("appointment.cancelled", r"\bcancel"),
    ("appointment.no_show", r"no.?show|miss(es|ed)? (an |a |their )?(appointment|session|visit)"),
    ("payment.failed", r"(payment|charge|card)\b.*\b(fail|declin)|(fail|declin)\w*.*\b(payment|charge|card)"),
    ("form.submitted", r"submit|fills? (out|in)|complet\w+ .*(form|phq|intake|consent)|phq.?9 score"),
    ("appointment.booked", r"books?\b|booked|schedules? (an |a )?(appointment|session|visit)"),
    ("message.received", r"messages? us|sends? (us )?a message|message (is )?received|after.hours"),
    ("tag.added", r"tagged|tag (is )?added"),
]


def refusal(text: str) -> str:
    low = text.lower()
    return next((why for pattern, why in REFUSED.items() if re.search(pattern, low)), "")


def detect_trigger(text: str) -> str:
    low = text.lower()
    return next((t for t, pattern in TRIGGER_WORDS if re.search(pattern, low)), "")


def offline_rule(text: str) -> dict | None:
    low = text.lower()
    trigger = detect_trigger(low)
    if not trigger:
        return None
    fields = catalog.TRIGGERS[trigger]["fields"]
    conditions = []
    if "visit_type" in fields:
        conditions += [{"field": "visit_type", "op": "is", "value": v} for v in fields["visit_type"]
                       if re.search(rf"\b{v}\b (appointment|session|visit)", low)][:1]
    if "form" in fields:
        found = "phq9" if re.search(r"phq.?9", low) else next((v for v in ("intake", "consent") if v in low), "")
        if found:
            conditions.append({"field": "form", "op": "is", "value": found})
    if "score" in fields and (m := re.search(r"score\D{0,20}?(\d+)", low.replace("phq-9", "phq").replace("phq9", "phq"))):
        conditions.append({"field": "score", "op": "at_least", "value": int(m.group(1))})
    if "amount" in fields and (m := re.search(r"(?:over|at least|above) \$?(\d+)", low)):
        conditions.append({"field": "amount", "op": "at_least", "value": int(m.group(1))})

    actions: list[tuple[int, dict]] = []

    def add(pattern: str, action: dict) -> None:
        if m := re.search(pattern, low):
            actions.append((m.start(), action))

    add(r"wait.?list", {"type": "offer_waitlist"})
    template = {"appointment.no_show": "reschedule", "appointment.cancelled": "reschedule", "payment.failed": "payment-link",
                "message.received": "after-hours"}.get(trigger, "welcome")
    add(r"\btext\b|\bsms\b", {"type": "send_sms", "template": template})
    add(r"\bemail", {"type": "send_email", "template": template})
    add(r"send (them |the client )?(the |an? )?(intake|consent|phq.?9)( form)?",
        {"type": "send_form", "form": "consent" if "send them the consent" in low or "send the consent" in low else
         "phq9" if re.search(r"send [^,.]*phq", low) else "intake"})
    if m := re.search(r"(task|ask|tell|alert|notify)\b[^,.]*?(front.?desk|clinician|therapist|billing)", low):
        who = m.group(2)
        assignee = "billing" if who == "billing" else "clinician" if who in ("clinician", "therapist") else "front-desk"
        actions.append((m.start(), {"type": "create_task", "assignee": assignee}))
    if m := re.search(r"\btag\w* (them |the client )?(as |with )?[\"']?(no.show|follow.up|billing.hold|new.client)", low):
        actions.append((m.start(), {"type": "add_tag", "tag": re.sub(r"[ _]", "-", m.group(3))}))
    add(r"(retry|re-?run|charge) (the |their )?(charge|card|payment)|charge (them )?again", {"type": "retry_charge"})
    add(r"chart note", {"type": "draft_chart_note"})
    if not actions:
        return None
    return {"trigger": trigger, "conditions": conditions, "actions": [a for _, a in sorted(actions, key=lambda x: x[0])]}


def _prompt() -> str:
    triggers = "\n".join(
        f'- "{k}": {t["label"].lower()}. Condition fields: '
        + ", ".join(f"{f} ({'a number' if v == 'number' else ' or '.join(v)})" for f, v in t["fields"].items())
        for k, t in catalog.TRIGGERS.items())
    actions = "\n".join(
        "- " + json.dumps({"type": k, **{p: "|".join(v) for p, v in a["params"].items()}}) for k, a in catalog.ACTIONS.items())
    example = {"trigger": "appointment.booked", "conditions": [{"field": "new_client", "op": "is", "value": "yes"}],
               "actions": [{"type": "send_form", "form": "intake"}, {"type": "create_task", "assignee": "front-desk"}]}
    return (
        "Turn a medical or dental practice's request into one automation rule. Reply with one JSON object and nothing else.\n"
        'op is exactly "is" or "at_least". Use "conditions": [] unless the request states a condition. '
        "Where an action shows a|b, pick one. Keep actions in the order asked.\n"
        f"Triggers:\n{triggers}\nActions:\n{actions}\n"
        "Request: When a new client books, send them the intake form and ask the front desk to call.\n"
        f"Reply: {json.dumps(example)}"
    )


OP_SYNONYMS = {"=": "is", "==": "is", "equals": "is", ">=": "at_least", "gte": "at_least"}


def _normalise(rule: object) -> object:
    if isinstance(rule, dict) and isinstance(rule.get("conditions"), list):
        for c in rule["conditions"]:
            if isinstance(c, dict) and isinstance(c.get("op"), str):
                c["op"] = OP_SYNONYMS.get(c["op"], c["op"])
    return rule


def draft(text: str, visitor: str = "", use_model: bool = True) -> dict:
    if why := refusal(text):
        return {"status": "refused", "reason": why, "source": "safety rule in code", "notes": []}
    notes: list[str] = []
    reply = None
    if use_model:
        try:
            reply = llm.chat(_prompt(), f"Request: {text}\nReply:", visitor, max_tokens=250)
        except llm.LimitReached:
            notes.append("The free model's rate limit was reached, so fixed rules answered.")
    rule, rejected = None, False
    if reply:
        try:
            rule = _normalise(json.JSONDecoder().raw_decode(reply.text[reply.text.index("{"):])[0])
        except ValueError:
            notes.append("The model did not return a rule we could read.")
        if rule is not None:
            problems = catalog.validate(rule)
            wanted = detect_trigger(text)
            if not problems and wanted and rule["trigger"] != wanted:
                problems = [f"The request describes '{catalog.TRIGGERS[wanted]['label']}', the draft starts on something else."]
            if problems:
                notes.append("Model draft rejected: " + " ".join(problems))
                rule = None
        rejected = rule is None
    source = llm.source_label(reply if rule else None, used_fallback=rejected)
    if not use_model:
        source = "fixed rules (no model was asked)"
    if rule is None:
        rule = offline_rule(text)
    if rule is None or catalog.validate(rule):
        return {"status": "unclear", "source": source, "notes": notes,
                "reason": "I could not turn that into a rule. Say what happens first, then what to do. "
                          "Example: when a patient cancels, offer the slot to the waitlist and create a task for the front desk."}
    rule = {"trigger": rule["trigger"], "conditions": rule.get("conditions", []), "actions": rule["actions"]}
    return {"status": "ok", "rule": rule, "summary": catalog.describe(rule), "source": source, "notes": notes}
