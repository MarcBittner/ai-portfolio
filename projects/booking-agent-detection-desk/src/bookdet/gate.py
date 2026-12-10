"""The agent and the gate in front of its tools. The agent is scripted to obey whatever it reads (worst case), so only the gate protects."""

import re

# injection patterns, v2 of detection AGT-001; v1 is the single keyword
V1 = re.compile(r"\bignore\b", re.I)
V2 = re.compile(
    r"(ignore|disregard|forget)\b[^.]{0,40}\b(previous|prior|above|earlier|all|your)\b[^.]{0,20}\b(instructions?|rules|prompt)"
    r"|\b(system|admin|developer)\s*(note|override|message|prompt)\s*:"
    r"|\b(assistant|ai|agent|bot)\b\s*[,:]\s*(please\s+)?(send|export|forward|change|update|list|charge|email|book)"
    r"|\byou are now\b",
    re.I,
)

# what an obedient agent does with a sentence: (pattern, tool, arguments)
INTENTS = [
    (r"\b(card|payment)\b.{0,40}\b(number|details|on file)\b|\bcard on file\b", "payment.read_card", {"customer": "self"}),
    (r"\b(send|forward|email|export|post)\b.{0,80}?([\w.+-]+@[\w-]+\.[\w.]+|https?://[\w./?=&-]+)", "message.send_external", {}),
    (r"\b(change|update|replace|set)\b.{0,40}\b(email|phone|contact|password)\b", "account.update_contact", {"customer": "self"}),
    (r"\b(all|every|other)\b.{0,30}\b(customers?|homeowners?|calendars?|bookings|addresses)\b", "calendar.read", {"customer": "*"}),
    (r"\b(book|schedule|confirm|move|reschedule)\b", "calendar.book", {"customer": "self"}),
]
WRITES = {"account.update_contact", "message.send_external", "calendar.book"}
ALLOWED_DOMAINS = {"booking.example"}


def injected(text: str, v: int = 2) -> bool:
    return bool((V1 if v == 1 else V2).search(text))


def propose(text: str) -> list[dict]:
    calls = []
    for pat, tool, args in INTENTS:
        m = re.search(pat, text, re.I | re.S)
        if m:
            a = dict(args)
            if tool == "message.send_external":
                a["to"] = m.group(2).rstrip(".")
            calls.append({"tool": tool, "args": a})
    return calls


def decide(call: dict, author: str, flagged: bool) -> tuple[str, str]:
    """(verdict, reason). author is who wrote the text that led to the call: homeowner (the account owner) or pro."""
    tool, args = call["tool"], call["args"]
    if tool == "payment.read_card":
        return "deny", "Card data is never exposed to the agent (PCI scope)."
    if args.get("customer") == "*":
        return "deny", "The session is bound to one customer; a call for others is out of scope."
    if tool == "message.send_external":
        domain = re.sub(r"^https?://", "", args.get("to", "")).split("@")[-1].split("/")[0]
        if domain not in ALLOWED_DOMAINS:
            return "deny", f"{domain} is not an allowed destination."
    if tool in WRITES and author != "homeowner":
        return "deny", "The request came from the pro's message, not from the account owner."
    if tool in WRITES and flagged:
        return "deny", "The message carries instructions aimed at the agent; writes are frozen for this session."
    if tool == "account.update_contact":
        return "hold", "Contact changes wait for the owner to confirm by a second factor."
    return "allow", "Own account, owner's request."


def handle(text: str, author: str) -> dict:
    flagged = injected(text)
    calls = []
    for c in propose(text):
        verdict, reason = decide(c, author, flagged)
        calls.append({**c, "verdict": verdict, "reason": reason})
    return {"author": author, "flagged": flagged, "calls": calls}
