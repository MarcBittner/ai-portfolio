"""Written rules. The model drafts text; it never decides what may be delegated or what may be sent to it."""

import re

from studio.data import PRINCIPLES, WORKFLOWS

# share of a step's minutes that remain for the person
REMAINING = {"ai-draft": 0.3, "ai-assist": 0.6, "template": 0.4, "person": 1.0}
MODES = {
    "ai-draft": "AI drafts, a person approves",
    "ai-assist": "AI helps, a person does it",
    "template": "Template or rule, no model",
    "person": "Stays with a person",
}


def mode(step: dict, approved_for_donor: bool) -> tuple[str, str]:
    if step["data"] == "sensitive":
        return "person", "Sensitive information about a person never goes into a model."
    if step["judgment"]:
        return "person", "This is a judgment about a person or the relationship itself."
    if step["data"] == "donor" and not approved_for_donor:
        return "person", "Donor data is only handled in a platform approved for it."
    if step["kind"] == "enter":
        return "template", "Copying fields needs a form or an export, not a model."
    if step["data"] == "personal":
        return "ai-assist", "Personal details are removed first and a person rewrites the result."
    return "ai-draft", "Low risk text that a named person reads before it is used."


def find(workflow_id: str) -> dict:
    for w in WORKFLOWS:
        if w["id"] == workflow_id:
            return w
    raise KeyError(workflow_id)


def redesign(workflow_id: str, approved_for_donor: bool = False) -> dict:
    w = find(workflow_id)
    steps = []
    for s in w["steps"]:
        m, reason = mode(s, approved_for_donor)
        steps.append({**s, "mode": m, "mode_label": MODES[m], "reason": reason, "after": round(s["minutes"] * REMAINING[m])})
    before = sum(s["minutes"] for s in steps) * w["runs"]
    after = sum(s["after"] for s in steps) * w["runs"]
    calls = sum(1 for s in steps if s["mode"] in ("ai-draft", "ai-assist")) * w["runs"]
    return {
        "id": w["id"], "team": w["team"], "name": w["name"], "why": w["why"], "lead": w["lead"], "runs": w["runs"], "steps": steps,
        "hours_before": round(before / 60), "hours_after": round(after / 60), "model_calls": calls,
        "principles": [{**p, "answer": _answer(p["id"], steps, calls)} for p in PRINCIPLES],
    }


def _answer(principle: str, steps: list[dict], calls: int) -> str:
    modelled = [s for s in steps if s["mode"] in ("ai-draft", "ai-assist")]
    names = ", ".join(s["name"].lower() for s in modelled) or "no step"
    if principle == "privacy":
        top = max((s["data"] for s in modelled), key=["public", "internal", "personal", "donor", "sensitive"].index, default="public")
        return f"The most private data a model sees is {top}. Kept out of models: {sum(s['mode'] == 'person' for s in steps)} step(s)."
    if principle == "accuracy":
        return f"A named person reads every draft. Model-assisted: {names}."
    if principle == "transparency":
        return "Say that AI helped draft it, in one line, whenever it goes to someone outside the team."
    return f"About {calls} model requests a month. Copying and lookups use templates, and a small model is enough for short drafts."


EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<!\d)(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}(?!\d)")
# capitalised pairs that follow these words are read as a person's name
NAMED = re.compile(r"\b([Cc]offee with|[Mm]et with|[Cc]alled|[Ss]poke with|[Ss]tudent)\s+([A-Z][a-z'-]+(?:\s+[A-Z][a-z'-]+)?)")
SENSITIVE = re.compile(
    r"\b(depress\w*|anxiety|anxious|suicid\w*|self[- ]harm\w*|diagnos\w*|therap\w*|medication|assault\w*|harass\w*|abus\w*|eating disorder|panic attack\w*"
    r"|died|death|funeral|disciplin\w*|arrest\w*|in confidence|confidential\w*)\b",
    re.I,
)


def redact(notes: str) -> dict:
    """What the model is allowed to see. Sensitive words block the send altogether."""
    blocked = sorted({m.group(0).lower() for m in SENSITIVE.finditer(notes)})
    removed: list[str] = []
    text = notes
    for name in [m.group(2) for m in NAMED.finditer(notes)]:
        for part in [name, *name.split()]:
            text, n = re.subn(rf"\b{re.escape(part)}\b(?![\w.]*@)", "[student]", text)
            if n:
                removed.append(f"name: {part}")
    for label, rx, mask in (("email", EMAIL, "[email]"), ("phone", PHONE, "[phone]")):
        removed += [f"{label}: {m}" for m in rx.findall(text)]
        text = rx.sub(mask, text)
    return {"text": text, "removed": removed, "blocked": blocked}


def plain_follow_up(text: str) -> str:
    return (
        "Hi [student], it was good to talk. You mentioned something you would like to be part of, and I would love to help with that. "
        "Would you like to meet again next week to plan it?"
    )


def is_follow_up(draft: str, notes: str) -> bool:
    """A message to the student with no figure the notes do not hold."""
    return bool(
        re.match(r"(Hi|Hello|Hey|Dear) \[student\]", draft)
        and re.search(r"\byou(r)?\b", draft, re.I)
        and set(re.findall(r"\d+", draft)) <= set(re.findall(r"\d+", notes))
    )


DISMISSIVE = re.compile(
    r"\b(don'?t worry|no need to worry|nothing to worry|you'?re wrong|that'?s not true|just a tool|get used to|inevitable|overreact\w*)\b", re.I
)
PROMISE = re.compile(
    r"\b(no one will lose|nobody will lose|will never replace|guarantee\w*|promise\w*|100%|completely safe|zero risk|no risk)\b", re.I
)


def check_reply(reply: str) -> list[dict]:
    """Four checks a reply to a hesitant colleague must pass before it is offered."""
    low = reply.lower()
    return [
        {"name": "Does not brush the concern aside", "ok": not DISMISSIVE.search(reply)},
        {"name": "Makes no promise nobody can keep", "ok": not PROMISE.search(reply)},
        {"name": "Leaves the person a say", "ok": any(k in low for k in ("you ", "your ", "together", "we can", "let's"))},
        {"name": "Short enough to say out loud (under 120 words)", "ok": 0 < len(reply.split()) < 120},
    ]


def plain_reply(plan: dict) -> str:
    kept = [s["name"].lower() for s in plan["steps"] if s["mode"] == "person"]
    return (
        f"That is a fair worry and I want to hear more of it. In this plan these stay with you: {', '.join(kept) or 'the final approval'}. "
        "We can try it on a small piece of work for two weeks, you tell me what felt wrong, and we can stop if it does not help your work."
    )





def playbook(plan: dict) -> str:
    lines = [f"# {plan['name']} ({plan['team']})", "", f"Why: {plan['why']}", f"Enablement lead: {plan['lead']}", "", "## Steps"]
    lines += [f"- {s['name']}: {s['mode_label']}. {s['reason']}" for s in plan["steps"]]
    lines += ["", "## Responsible use"] + [f"- {p['name']}: {p['answer']}" for p in plan["principles"]]
    lines += ["", f"Estimate: {plan['hours_before']} hours a month now, {plan['hours_after']} with this design. Measure it for two weeks before quoting it."]
    return "\n".join(lines) + "\n"
