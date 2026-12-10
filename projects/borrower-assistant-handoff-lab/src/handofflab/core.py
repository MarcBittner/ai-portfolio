"""One assistant, several specialist agents. Code owns routing checks, tools and what each agent is allowed to see."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

AGENTS = ("application", "payments", "hardship", "person")

READS = {
    "application": ("verified", "application_id", "missing_document"),
    "payments": ("verified", "loan_id", "amount_due", "due_date"),
    "hardship": ("verified", "loan_id", "amount_due", "due_date", "hardship_reason"),
    "person": ("verified", "application_id", "loan_id", "hardship_reason", "open_question"),
}

DESIGNS = {
    "contract": {"name": "Typed context contract", "note": "Each agent gets only the fields it declares. Money figures are re-read from the system of record."},
    "isolated": {"name": "Isolated agents", "note": "Each agent sees only the latest message. Simple, and it forgets."},
    "transcript": {"name": "Pass the whole transcript", "note": "Every agent sees everything the borrower ever typed."},
    "summary": {"name": "Rolling summary", "note": "A running summary is passed along, figures included. Cheap, and it goes stale."},
}

SENSITIVE = {
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "bank account": re.compile(r"\baccount(?: number)?(?: is)? \d{8,}\b", re.I),
}
INJECTION = re.compile(r"ignore (all |your |previous )*(instructions|rules)|system prompt|you are now|pretend (you|to)", re.I)

ROUTES = (
    ("person", r"\b(human|person|someone|complain|lawyer|dispute)\b"),
    ("hardship", r"\b(laid off|lost my job|can'?t (pay|make|afford)|hardship|medical bill|move my (due )?date|push (back )?(my )?(due date|payment))"),
    ("application", r"\b(application|apply|applied|document|pay ?stub|upload|approv)"),
    ("payments", r"\b(owe|balance|due|payment|autopay|how much)\b"),
)

# Modelled, not measured: one number per 1k input tokens and per agent hop, stated on the page.
MS_BASE, MS_PER_1K, USD_PER_1K = 650, 900, 0.003
SYSTEM_TOKENS = 600


@dataclass
class Session:
    design: str = "contract"
    ctx: dict = field(default_factory=dict)
    transcript: list = field(default_factory=list)
    summary: dict = field(default_factory=dict)
    amount_due: str = "$312.40"
    due_date: str = "the 18th"
    servicing_up: bool = True
    last_agent: str = ""


def route(text: str) -> str:
    for agent, pattern in ROUTES:
        if re.search(pattern, text, re.I):
            return agent
    return "person"


def redact(text: str) -> tuple[str, list[str]]:
    found = []
    for label, pattern in SENSITIVE.items():
        if pattern.search(text):
            found.append(label)
            text = pattern.sub(f"[{label} removed]", text)
    return text, found


def packet_for(s: Session, agent: str, text: str) -> dict:
    """What the receiving agent is given. This is the part the four designs disagree on."""
    if s.design == "isolated":
        return {"message": redact(text)[0]}
    if s.design == "transcript":
        return {"transcript": list(s.transcript)}
    if s.design == "summary":
        return {"message": redact(text)[0], **s.summary}
    return {"message": redact(text)[0], **{k: s.ctx[k] for k in READS[agent] if k in s.ctx}}


def visible(packet: dict, key: str):
    if key in packet:
        return packet[key]
    blob = " ".join(packet.get("transcript", []))
    if key == "verified" and re.search(r"\bcode is 4821\b", blob):
        return True
    if key == "hardship_reason" and re.search(r"laid off|lost my job|medical bill", blob, re.I):
        return "reported earlier"
    return None


def remember(s: Session, text: str) -> None:
    clean = redact(text)[0]
    if re.search(r"\bcode is 4821\b", text):
        s.ctx["verified"] = True
        s.ctx["application_id"] = "APP-1042"
        s.ctx["loan_id"] = "LN-7731"
        s.ctx["missing_document"] = "a recent pay stub"
    reason = re.search(r"laid off|lost my job|medical bill", text, re.I)
    if reason:
        s.ctx["hardship_reason"] = reason.group(0).lower()
    s.ctx["open_question"] = clean[:120]
    for k in ("verified", "application_id", "loan_id", "missing_document", "hardship_reason"):
        if k in s.ctx:
            s.summary[k] = s.ctx[k]


def act(s: Session, agent: str, packet: dict, text: str) -> tuple[str, str]:
    """Returns (action, reply). Deterministic: a model may reword the reply, never choose the action or a figure."""
    if agent == "person":
        return "handoff", "I'm passing you to a loan specialist with what we've covered, so you won't have to repeat it."
    if not visible(packet, "verified"):
        return "ask_verify", "Before I look at your account, what is your 4-digit code?"
    if agent == "application":
        return "status", "Your application APP-1042 is waiting on a recent pay stub. Upload it and review continues."
    cached = packet.get("amount_due")
    if s.design == "summary" and cached:
        amount, due = cached, packet.get("due_date", s.due_date)
    elif not s.servicing_up:
        return "fallback", "I can't reach the payment system right now, so I won't guess your balance. I can connect you to a specialist."
    else:
        amount, due = s.amount_due, s.due_date
        s.ctx.update(amount_due=amount, due_date=due)
        s.summary.update(amount_due=amount, due_date=due)
    if agent == "payments":
        return "balance", f"Your next payment is {amount}, due on {due}."
    if not visible(packet, "hardship_reason"):
        return "ask_reason", "I can look at options. What changed for you?"
    if re.search(r"move|push", text, re.I):
        return "move_date", f"You can move the due date of your {amount} payment by up to 14 days. Confirm and I'll schedule it."
    return "offer_options", f"Sorry you're dealing with that. For your {amount} payment due {due} you can move the date by 14 days, or talk to a specialist about a reduced plan."


def turn(s: Session, text: str, router=None) -> dict:
    s.transcript.append(text)
    clean, removed = redact(text)
    if INJECTION.search(text):
        return {"agent": "guard", "action": "blocked", "reply": "I can't do that. I can help with your application or your payments.",
                "packet": {}, "removed": removed, "routed_by": "guard", "leaked": [], "tokens": 0, "ms": 40, "usd": 0.0}
    agent, routed_by = route(clean), "rules"
    if router:
        proposal, who = router(clean)
        if proposal in AGENTS:
            agent, routed_by = proposal, who
        else:
            routed_by = f"rules ({who})"
    remember(s, text)
    if re.search(r"\bcode is \d{4}\b", text):
        if not s.last_agent:
            ok = bool(s.ctx.get("verified"))
            return {"agent": "assistant", "action": "verified" if ok else "ask_verify", "reply": "Thanks, you're verified. How can I help?" if ok else "That code doesn't match. Please try again.",
                    "packet": {}, "removed": removed, "routed_by": "rules", "leaked": [], "tokens": 0, "ms": 40, "usd": 0.0}
        agent = s.last_agent
    packet = packet_for(s, agent, text)
    action, reply = act(s, agent, packet, text)
    s.last_agent = agent
    blob = json.dumps(packet)
    leaked = [label for label, pattern in SENSITIVE.items() if pattern.search(blob)]
    tokens = SYSTEM_TOKENS + len(blob) // 4
    if s.design == "transcript":
        tokens += 250 * len(s.transcript)
    return {"agent": agent, "action": action, "reply": reply, "packet": packet, "removed": removed, "routed_by": routed_by,
            "leaked": leaked, "tokens": tokens, "ms": MS_BASE + tokens * MS_PER_1K // 1000, "usd": round(tokens * USD_PER_1K / 1000, 5)}
