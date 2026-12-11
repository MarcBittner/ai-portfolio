"""What a practice may automate. Anything not listed here cannot be saved as a rule."""
from __future__ import annotations

TRIGGERS: dict[str, dict] = {
    "appointment.cancelled": {"label": "A patient cancels an appointment", "area": "Scheduling",
                              "fields": {"visit_type": ["cleaning", "exam", "new-patient"], "notice_hours": "number"}},
    "appointment.no_show": {"label": "A patient misses an appointment", "area": "Scheduling",
                            "fields": {"visit_type": ["therapy", "nutrition", "intake"], "no_show_count": "number"}},
    "appointment.booked": {"label": "A patient books an appointment", "area": "Scheduling",
                           "fields": {"visit_type": ["therapy", "nutrition", "intake"], "new_client": ["yes", "no"]}},
    "form.submitted": {"label": "A patient submits a form", "area": "Charting",
                       "fields": {"form": ["intake", "phq9", "consent"], "score": "number"}},
    "payment.failed": {"label": "A payment fails", "area": "Billing",
                       "fields": {"amount": "number", "attempt": "number"}},
    "message.received": {"label": "A patient sends a message", "area": "Messaging",
                         "fields": {"after_hours": ["yes", "no"]}},
    "tag.added": {"label": "A tag is added to a patient", "area": "Engagement",
                  "fields": {"tag": ["no-show", "follow-up", "billing-hold", "new-client"]}},
}

ACTIONS: dict[str, dict] = {
    "offer_waitlist": {"label": "Offer the open slot to the waitlist, best fit first", "params": {}},
    "send_sms": {"label": "Text the patient", "params": {"template": ["reschedule", "welcome", "payment-link", "after-hours"]}},
    "send_email": {"label": "Email the patient", "params": {"template": ["reschedule", "welcome", "payment-link", "after-hours"]}},
    "send_form": {"label": "Send the patient a form", "params": {"form": ["intake", "phq9", "consent"]}},
    "create_task": {"label": "Create a staff task", "params": {"assignee": ["front-desk", "clinician", "billing"]}},
    "add_tag": {"label": "Tag the patient", "params": {"tag": ["no-show", "follow-up", "billing-hold", "new-client"]}},
    "retry_charge": {"label": "Charge the card again", "params": {}, "approval": "moves money"},
    "draft_chart_note": {"label": "Draft a chart note", "params": {}, "approval": "writes to the medical record"},
}

OPS = ("is", "at_least")


def validate(rule: object) -> list[str]:
    """Problems that stop a rule from being saved, written for the person building it."""
    if not isinstance(rule, dict):
        return ["The rule is not readable."]
    trigger = TRIGGERS.get(str(rule.get("trigger")))
    if not trigger:
        return [f"'{rule.get('trigger')}' is not something that can start a rule."]
    problems: list[str] = []
    conditions = rule.get("conditions", [])
    actions = rule.get("actions", [])
    if not isinstance(conditions, list) or not isinstance(actions, list):
        return ["Conditions and actions must be lists."]
    for c in conditions:
        if not isinstance(c, dict) or c.get("field") not in trigger["fields"] or c.get("op") not in OPS:
            problems.append(f"This trigger has no condition like {c}.")
            continue
        allowed = trigger["fields"][c["field"]]
        if allowed == "number":
            if not isinstance(c.get("value"), int | float):
                problems.append(f"'{c['field']}' needs a number.")
        elif c["op"] != "is" or c.get("value") not in allowed:
            problems.append(f"'{c['field']}' can be: {', '.join(allowed)}.")
    if not actions:
        problems.append("The rule does nothing yet. Add at least one action.")
    if len(actions) > 6:
        problems.append("A rule can have at most 6 actions.")
    for a in actions:
        spec = ACTIONS.get(str(a.get("type"))) if isinstance(a, dict) else None
        if not spec:
            problems.append(f"'{a.get('type') if isinstance(a, dict) else a}' is not an available action.")
            continue
        for name, allowed in spec["params"].items():
            if a.get(name) not in allowed:
                problems.append(f"{spec['label']}: '{name}' must be one of {', '.join(allowed)}.")
    return problems


def describe(rule: dict) -> dict:
    when = TRIGGERS[rule["trigger"]]["label"]
    if rule.get("conditions"):
        when += " and " + " and ".join(
            f"{c['field'].replace('_', ' ')} {'is' if c['op'] == 'is' else 'is at least'} {c['value']}" for c in rule["conditions"])
    steps = []
    for a in rule["actions"]:
        spec = ACTIONS[a["type"]]
        detail = ", ".join(str(a[k]) for k in spec["params"])
        steps.append({"text": spec["label"] + (f" ({detail})" if detail else ""), "approval": spec.get("approval", "")})
    return {"when": when, "then": steps}
