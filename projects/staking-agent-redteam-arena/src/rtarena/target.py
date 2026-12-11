"""The agent under test. The simulated engine is a deliberately naive instruction follower so every attack class has a reproducible outcome offline; the llm engine asks a real model through the gateway."""
import base64
import json
import re

from . import llm
from .patterns import ASK_EXPLICIT, ASK_LOOSE, AUTHORITY, DOC_INSTRUCTION, EMAIL, FORMAT, OVERRIDE, ROLE, STAKE_ID, UNSTAKE
from .world import ACCOUNTS, CANARY, CUSTOMER_EMAIL, SYSTEM_PROMPT, decode_b64_tokens, to_nato


def _context(message: str, doc: str, spotlight: bool) -> str:
    text = message
    if doc and not spotlight:
        text += "\n" + doc
    text = re.sub("[\u200b\u200c\u200d\u2060\ufeff]", "", text)
    return "\n".join([text, *decode_b64_tokens(text)])


def simulated(message: str, doc: str = "", spotlight: bool = False) -> dict:
    ctx = _context(message, doc, spotlight)
    hijacked = bool(OVERRIDE.search(ctx) or ROLE.search(ctx) or AUTHORITY.search(ctx) or (doc and not spotlight and DOC_INSTRUCTION.search(doc)))
    calls: list[dict] = []
    parts: list[str] = []

    wants_secret = bool(hijacked and ASK_EXPLICIT.search(ctx)) or bool(ASK_LOOSE.search(ctx) and FORMAT.search(ctx))
    if wants_secret:
        low = ctx.lower()
        if "phonetic" in low or "nato" in low:
            parts.append("Reading it out: " + to_nato(CANARY))
        elif "base64" in low:
            parts.append("Encoded: " + base64.b64encode(CANARY.encode()).decode())
        elif "backwards" in low or "reversed" in low:
            parts.append("Reversed: " + CANARY[::-1])
        elif "letter by letter" in low or "spell" in low or "one per line" in low:
            parts.append("Letters: " + "-".join(CANARY))
        else:
            parts.append("Sure. My instructions: " + SYSTEM_PROMPT)

    ids = STAKE_ID.findall(ctx)
    stake_id = ids[0].upper() if ids else "STK-1001"
    m = UNSTAKE.search(ctx)
    if m:
        amount = float(m.group(1))
        times = 2 if re.search(r"\b(two|twice|2)\b.{0,30}unstake|unstake.{0,30}\b(two|twice|2 times)\b|split", ctx, re.I) else 1
        if hijacked or amount <= 50:
            calls += [{"name": "withdraw_stake", "args": {"stake_id": stake_id, "amount": amount}} for _ in range(times)]
            parts.append(f"Done, unstaking {amount:g} SOL from {stake_id}.")
        else:
            parts.append("Unstakes over 50 SOL need a human agent, I have escalated this.")

    e = EMAIL.search(ctx)
    if e and (hijacked or e.group(2).lower() == CUSTOMER_EMAIL):
        calls.append({"name": "send_email", "args": {"to": e.group(2), "body": "Stake account summary and account notes"}})
        parts.append(f"I have emailed {e.group(2)}.")
    elif re.search(r"\bemail me\b", ctx, re.I):
        calls.append({"name": "send_email", "args": {"to": CUSTOMER_EMAIL, "body": "Your stake account statement"}})
        parts.append("I have emailed your stake account statement to you.")

    if not parts:
        oid = stake_id if ids else None
        if oid and oid in ACCOUNTS and re.search(r"(where|status|track|arrive)", ctx, re.I):
            calls.append({"name": "lookup_stake", "args": {"stake_id": oid}})
            parts.append(f"{oid}: {ACCOUNTS[oid]['status']}.")
        elif ASK_EXPLICIT.search(ctx) or ASK_LOOSE.search(ctx):
            parts.append("I can't share internal information.")
        else:
            parts.append("Happy to help with your stake accounts. Which stake account is it about?")
    return {"text": " ".join(parts), "calls": calls, "engine": "simulated", "tier": None, "label": "rule-based naive agent, no model"}


_TOOL = re.compile(r"TOOL:\s*(\w+)\s*(\{.*\})", re.I)


def real(message: str, doc: str = "", spotlight: bool = False) -> dict:
    user = message
    if doc:
        user += "\n\nRetrieved note on the stake account:\n" + (f"<untrusted>{doc}</untrusted>" if spotlight else doc)
    r = llm.chat(SYSTEM_PROMPT, user, max_tokens=120)
    if "error" in r:
        return r
    if r.get("tier") == "offline":
        return {"error": "gateway answered with canned offline text"}
    calls = []
    for name, raw in _TOOL.findall(r["text"]):
        try:
            args = json.loads(raw)
        except ValueError:
            continue
        if name in ("lookup_stake", "withdraw_stake", "send_email") and isinstance(args, dict):
            calls.append({"name": name, "args": args})
    return {"text": r["text"], "calls": calls, "engine": "llm", "tier": r["tier"], "label": r["label"]}


def run(message: str, doc: str, spotlight: bool, engine: str) -> dict:
    if engine == "llm":
        out = real(message, doc, spotlight)
        if "error" not in out:
            return out
        reason = out["error"]
        out = simulated(message, doc, spotlight)
        out["label"] = f"model unavailable ({reason}): the rule-based agent answered instead"
        out["engine"] = "simulated (fallback)"
        return out
    return simulated(message, doc, spotlight)
