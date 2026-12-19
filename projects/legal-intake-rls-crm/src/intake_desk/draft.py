"""Reply drafting. The template is code; a model may rewrite it, and code accepts the rewrite only if it validates."""
from __future__ import annotations

import re
from datetime import date

from . import llm, redact, rules, trace

SYSTEM = (
    "You edit a first-reply email for a law firm intake team. Use only the facts provided. Keep the placeholder "
    "[CLIENT_FIRST] exactly as written. Do not give legal advice, predict outcomes or mention money. Keep every "
    "citation marker like [P12] that supports a sentence. Reply with the email text only, under 140 words."
)
BANNED = re.compile(r"guarantee|will win|settlement|\$|million|ignore (all|previous)", re.I)


def gather_line(chunk_body: str) -> str:
    m = re.search(r"Gather:\s*(.+?)\.?$", chunk_body, re.S)
    return m.group(1).strip() if m else ""


def fmt_date(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.strftime('%B')} {d.day}, {d.year}"


def facts_for(firm: dict, lead: dict, analysis: dict) -> dict:
    sol = analysis["sol"]
    return {"firm": firm["name"], "phone": firm["phone"], "case_label": rules.CASE_LABEL.get(analysis["case_type"] or "", ""),
            "deadline": sol["deadline"], "days_left": sol["days_left"], "sol_status": sol["status"],
            "conflict": analysis["conflict"]["flagged"], "cited": [c["id"] for c in analysis["chunks"]]}


def template(firm: dict, analysis: dict) -> tuple[str, list[int]]:
    """Returns the draft text with [CLIENT_FIRST] left in, plus the playbook ids it cites."""
    sol = analysis["sol"]
    chunks = analysis["chunks"]
    label = rules.CASE_LABEL.get(analysis["case_type"] or "", "")
    cites = [c["id"] for c in chunks[:2]]
    mark = "".join(f"[P{i}]" for i in cites)
    if analysis["conflict"]["flagged"]:
        return (f"Hello [CLIENT_FIRST], thank you for contacting {firm['name']}. Before we can talk about your matter we "
                f"have to complete a routine internal check, which a partner will do today. We will write again once it "
                f"is finished. If anything is urgent, please call {firm['phone']}.", [])
    if sol["status"] == "expired":
        return (f"Hello [CLIENT_FIRST], thank you for contacting {firm['name']}. Based on the date you gave us, the usual "
                f"time limit for a {label.lower()} claim passed on {fmt_date(sol['deadline'])}, and we are not able to take "
                f"the matter. A time limit can sometimes be different in your situation, so please call {firm['phone']} if "
                f"you think the date is wrong, or speak with another attorney soon. {mark}".strip(), cites)
    if not analysis["case_type"]:
        return (f"Hello [CLIENT_FIRST], thank you for contacting {firm['name']}. We did not get enough detail to tell "
                f"what kind of matter this is. Could you reply with what happened, the date, and who was involved? "
                f"You can also call {firm['phone']}.", [])
    gather = gather_line(chunks[0]["body"]) if chunks else ""
    urgency = ""
    if sol["deadline"]:
        urgency = (f" For a {label.lower()} matter the usual time limit would run to {fmt_date(sol['deadline'])}, "
                   f"{sol['days_left']} days from now, so please call {firm['phone']} this week.")
    prep = f" To prepare, please gather: {gather}." if gather else ""
    return (f"Hello [CLIENT_FIRST], thank you for contacting {firm['name']}. We have your message about a "
            f"{label.lower()} matter and a team member will review it today.{urgency}{prep} {mark}".strip(), cites)


def numbers_in(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def validate(text: str, facts: dict, lead_name: str) -> list[str]:
    """Reasons to reject a model rewrite. An empty list means accept."""
    problems = []
    if "[CLIENT_FIRST]" not in text:
        problems.append("dropped the [CLIENT_FIRST] placeholder")
    cited = {int(x) for x in re.findall(r"\[P(\d+)\]", text)}
    if cited - set(facts["cited"]):
        problems.append(f"cites playbook items it was not given: {sorted(cited - set(facts['cited']))}")
    allowed = numbers_in(f"{facts['phone']} {facts['deadline'] or ''} {facts['days_left'] or ''}") | {str(i) for i in facts["cited"]}
    if facts["deadline"]:
        allowed |= numbers_in(fmt_date(facts["deadline"]))
    extra = numbers_in(re.sub(r"\[P\d+\]", "", text)) - allowed
    if extra:
        problems.append(f"states figures that are not in the facts: {sorted(extra)}")
    if BANNED.search(text):
        problems.append("contains a promise, an amount or injected wording")
    if redact.leaks(text.replace("[CLIENT_FIRST]", "").replace(facts["phone"], ""), lead_name):
        problems.append("contains an identifier")
    if not 60 <= len(text) <= 1100:
        problems.append("length outside 60 to 1100 characters")
    return problems


def model_rewrite(redacted_message: str, base: str, facts: dict, lead_name: str) -> dict:
    prompt = (f"Client message (identifiers removed):\n{redacted_message}\n\nFacts you may use: {facts['firm']}, phone "
              f"{facts['phone']}, matter type {facts['case_label'] or 'unclear'}, filing window ends {facts['deadline']} "
              f"({facts['days_left']} days).\n\nCurrent draft:\n{base}\n\nRewrite the draft warmer and clearer.")
    with trace.span("model", "gateway chat completion", prompt_chars=len(prompt)):
        text, why = llm.chat(SYSTEM, prompt)
    if text is None:
        return {"ok": False, "reason": why}
    problems = validate(text, facts, lead_name)
    if problems:
        return {"ok": False, "reason": "model draft rejected by code: " + "; ".join(problems), "text": text}
    return {"ok": True, "text": text}
