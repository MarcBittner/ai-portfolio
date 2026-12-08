"""Read a request, plan it, brief the approver. The model proposes; code checks every field it keeps."""

from __future__ import annotations

import re

from lifecycle import llm
from lifecycle.corpus import DEPARTMENTS
from lifecycle.parse import extract
from lifecycle.plan import make_plan
from lifecycle.tenant import Tenant

MAX_TOKENS = 60
MODEL_KEYS = ("kind", "department", "os")
DONE_WORDS = re.compile(r"\b(?:implemented|completed|done|applied|granted|approved|finished|success\w*)\b", re.I)


def read_request(text: str, t: Tenant, use_model: bool, visitor: str = "") -> tuple[dict, dict]:
    """Rules always produce the event. A model reading is kept only where it agrees with the rules."""
    ev = extract(text, list(t.hr))
    info = {"source": "offline rules (patterns over the request text)", "rejected_fields": []}
    if not (use_model and llm.enabled()):
        return ev, info
    system = "Extract fields from an IT request. Reply with one JSON object only."
    prompt = (f"{text}\n\nJSON keys: kind (joiner, mover or leaver), department "
              f"({', '.join(DEPARTMENTS)}), os (mac, windows or null).")
    try:
        reply = llm.chat(system, prompt, visitor, max_tokens=MAX_TOKENS)
    except llm.LimitReached:
        reply = None
    got = llm.parse_json(reply.text) if reply else None
    if not got:
        info["source"] = llm.label(reply, rejected=reply is not None)
        return ev, info
    bad = []
    for k in MODEL_KEYS:
        want = ev[k]
        have = got.get(k)
        if isinstance(have, str):
            have = have.strip()
        if have in ("null", "", None):
            have = None
        if k == "os" and ev["os"] is None:
            continue
        if have != want:
            bad.append(k)
    ok = len(MODEL_KEYS) - len(bad)
    note = (f"; {ok} of {len(MODEL_KEYS)} fields agree with the request text, rejected: "
            f"{', '.join(bad)} (rule values kept)") if bad else \
        f"; all {len(MODEL_KEYS)} fields agree with the request text"
    info.update(source=llm.label(reply) + note, rejected_fields=bad)
    return ev, info


def numbers_supported(text: str, allowed: list[int]) -> bool:
    return all(int(n) in allowed for n in re.findall(r"\d+", text))


def template_note(plan: dict) -> str:
    c, ev = plan["counts"], plan["event"]
    if plan["status"] == "blocked":
        return f"Blocked: {plan['gates'][0]['message']}"
    held = f", {c['held']} held for the security reviewer" if c["held"] else ""
    return (f"{ev['kind'].capitalize()} for {ev['name']}: {c['steps']} steps across "
            f"{c['systems']} systems{held}.")


def approver_note(plan: dict, use_model: bool, visitor: str = "") -> dict:
    rule = template_note(plan)
    if not (use_model and llm.enabled()) or plan["status"] == "blocked":
        return {"text": rule, "source": "offline template"}
    c = plan["counts"]
    system = "You write one-sentence approval requests for planned IT changes. Nothing has run yet."
    prompt = (f"Planned {plan['event']['kind']} change: {c['steps']} steps, {c['systems']} systems, "
              f"{c['held']} held for security review. Write one sentence under 25 words asking "
              "the approver to review it. Do not say it is done.")
    try:
        reply = llm.chat(system, prompt, visitor, max_tokens=MAX_TOKENS)
    except llm.LimitReached:
        reply = None
    allowed = [c["steps"], c["systems"], c["held"]]
    if reply and len(reply.text) <= 300 and numbers_supported(reply.text, allowed) \
            and not DONE_WORDS.search(reply.text):
        return {"text": reply.text, "source": llm.label(reply)}
    return {"text": rule, "source": llm.label(reply, rejected=reply is not None)}


def analyze(text: str, t: Tenant, use_model: bool, visitor: str = "") -> dict:
    ev, info = read_request(text, t, use_model, visitor)
    plan = make_plan(ev, t)
    return {**plan, "reading": info, "note": approver_note(plan, use_model, visitor)}
