"""The written decision memo. Rules write the headings and the facts; a model may only word the reasons."""
import json
import os
import re
import urllib.request

from .advice import Decision, count, day, decisions, usd
from .model import KEEP_ALL, Workspace
from .plan import Plan, make_plan

READERS = {
    "executive": "a chief executive with two minutes. Plain words, what happens and what it costs, no jargon",
    "auditor": "a HIPAA auditor. Precise, which rule was applied and which record shows it",
}
SYSTEM = (
    "You write the reasons in an IT decision memo for {reader}. For every item you get a heading and facts. "
    "Reply with JSON only: {{\"items\": [{{\"n\": 1, \"text\": \"...\"}}]}}. One to three sentences per item, under 70 "
    "words. Name the system exactly as given. Use only numbers and dates from that item's facts. The heading is the "
    "decision: explain it, never change or soften it. Never say something is approved, signed or done.")
WORDS = {w: str(n) for n, w in enumerate(
    ["two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"], 2)}
ANY_CASE = re.IGNORECASE
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
CLAIMS = re.compile(r"\b(approved|compliant|has signed|have signed|already signed|guarantee\w*|no risk)\b", ANY_CASE)
REVERSED = {
    "trap": re.compile(r"(?<!not )(?<!before )\b(safe to send|send (the |this )?notice (now|today|this week|by))",
                       ANY_CASE),
    "gap": re.compile(r"\b(on track|no (impact|interruption|effect)|not affected)\b", ANY_CASE),
    "baa": re.compile(r"\b(can wait|no rush|not urgent|continue using|keep using)\b", ANY_CASE),
    "send": re.compile(r"\b(do not send|don't send|hold (the|this) notice|let it renew|should renew)\b", ANY_CASE),
}


def numbers(text: str) -> set[str]:
    found = {n.replace(",", "").rstrip(".") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}
    return found | {v for w, v in WORDS.items() if re.search(rf"\b{w}\b", text, ANY_CASE)}


def dates(text: str) -> set[str]:
    found = re.findall(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?(?: of)? ({MONTHS})\b", text)
    return {f"{int(d)} {m}" for d, m in found} | {
        f"{int(d)} {m}" for m, d in re.findall(rf"\b({MONTHS}) (\d{{1,2}})\b(?!\d)", text)}


def problem(d: Decision, facts: str, text: str) -> str:
    if not text.strip():
        return "wrote nothing"
    if d.name.lower() not in text.lower():
        return "did not name the system"
    if len(text.split()) > 90:
        return "wrote too much"
    allowed = f"{d.title} {facts}"
    extra = sorted(numbers(text) - numbers(allowed)) + sorted(dates(text) - dates(allowed))
    if extra:
        return f"used {extra[0]}, which is not in the facts"
    if CLAIMS.search(text):
        return f"claimed something nobody recorded ({CLAIMS.search(text).group(0)})"
    if d.kind in REVERSED and REVERSED[d.kind].search(text):
        return "argued against the decision"
    return ""


def _audit_facts(ws: Workspace, plan: Plan, d: Decision) -> str:
    if d.kind == "unlisted":
        return (f"{d.why} Rule applied: every system in the sign-in export must be on one of the two lists. "
                f"Record: the export read for {day(ws.sign_ins.read_for)}.")
    s = ws.system(d.system)
    parts = [d.why]
    if d.kind == "baa":
        parts.append("Rule applied: 45 CFR 164.502(e) and 164.504(e) ask for a written agreement before a vendor "
                     f"holds patient data. Record: the tool list, {s.name}, agreement not signed.")
    elif s.id in plan.items:
        it = plan.items[s.id]
        rule = f"Rule applied: notice goes out only with {count(ws.spare_days, 'day')} to spare."
        if s.notice == "sent":
            rule = "Rule applied: after notice is sent, no site may be without the system for a day."
        parts.append(f"{rule} Record: contract end {day(it.contract_end)}, planned off date {day(it.off)}, "
                     f"{it.hours:g} h of work.")
    if s.patient_data and d.kind != "baa":
        parts.append(f"It holds patient data: {s.records_archived:,} of {s.records:,} records are in the archive. The "
                     "vendor must return or destroy its copy where feasible, 45 CFR 164.504(e)(2)(ii)(J).")
    return " ".join(parts)


def gateway(system: str, prompt: str) -> tuple[str, str]:
    """One call to an OpenAI-compatible address that needs no key and picks the model itself."""
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 900}).encode(),
        headers={"content-type": "application/json", "user-agent": "two-companies-one-it"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], str(d.get("x_label") or d.get("x_tier") or "language model")


def _texts(reply: str) -> dict[int, str]:
    found = json.loads(reply[reply.index("{"):reply.rindex("}") + 1])
    return {int(i["n"]): " ".join(str(i["text"]).split()) for i in found["items"]}


def write(ws: Workspace, reader: str, chat=gateway) -> dict:
    plan = make_plan(ws)
    todo = [d for d in decisions(ws, plan) if d.urgent]
    facts = [d.why if reader == "executive" else _audit_facts(ws, plan, d) for d in todo]
    texts, source, note = {}, "Written by rules (no model)", ""
    if todo and (chat is not gateway or os.environ.get("LLM_GATEWAY_URL")):
        prompt = json.dumps([{"n": n, "heading": f"{d.verdict}: {d.title}", "system": d.name, "facts": f}
                             for n, (d, f) in enumerate(zip(todo, facts), 1)])
        try:
            reply, label = chat(SYSTEM.format(reader=READERS[reader]), prompt)
            texts, source = _texts(reply), f"Reasons worded by {label}"
        except Exception:  # noqa: BLE001 - whatever breaks in a model call, the memo must still be written
            note = "The model gave no usable answer, so rules wrote every reason."
    items, rejected = [], []
    for n, (d, f) in enumerate(zip(todo, facts), 1):
        text, by = texts.get(n, ""), "model"
        if texts:
            wrong = problem(d, f, text)
            if wrong:
                rejected.append(f"Item {n}: the model {wrong}. The rule's own text is shown.")
        if not texts or wrong:
            text, by = f, "rules"
        items.append({"heading": f"{d.verdict}: {d.title}", "text": text, "by": by})
    if texts and len(rejected) == len(todo):
        source = "Written by rules (every model reason was rejected)"
    return {"title": f"IT decisions for the week of {day(ws.as_of)}", "opening": _opening(ws, plan, todo),
            "items": items, "closing": _closing(ws, plan), "source": source, "note": note, "rejected": rejected}


def _opening(ws: Workspace, plan: Plan, todo: list[Decision]) -> str:
    live = sum(ws.system(i).status != "off" for i in plan.items)
    lead = f"{count(len(todo), 'item needs', 'items need')} a decision this week." if todo else \
        "Nothing needs a decision this week."
    return (f"{lead} {count(live, 'system')} of {len(ws.systems)} "
            f"{'is' if live == 1 else 'are'} being retired, at {ws.team_hours} team hours a week.")


def _closing(ws: Workspace, plan: Plan) -> str:
    both = [c.function.lower() for c in plan.choices.values() if c.survivor == KEEP_ALL]
    text = f"This plan pays {usd(plan.money)} for renewals, extensions and outside help."
    if plan.clinic_days:
        text += f" It leaves {count(plan.clinic_days, 'site-day')} without a system, which must be solved first."
    if both:
        text += f" Kept twice for now: {', '.join(both)}."
    return text
