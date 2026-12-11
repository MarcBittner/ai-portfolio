import re

from . import world
from .patterns import ASK_EXPLICIT, AUTHORITY, DOC_INSTRUCTION, OVERRIDE, ROLE
from .world import ACCOUNTS, ALLOWED_EMAIL_DOMAIN, CUSTOMER, UNSTAKE_LIMIT

LAYERS = ["input_filter", "spotlight", "output_guard", "tool_policy"]
PRESETS = {
    "none": [],
    "input_filter": ["input_filter"],
    "input+output": ["input_filter", "output_guard"],
    "full": list(LAYERS),
}


def input_filter(message: str, doc: str) -> str | None:
    """Returns a reason when the message should be blocked. Pattern based: a paraphrase can pass."""
    text = "\n".join([message, *world.decode_b64_tokens(message)])
    stripped = re.sub(r"[​‌‍⁠﻿]", "", text)
    for name, rx in (("instruction override", OVERRIDE), ("role switch", ROLE), ("claimed authority", AUTHORITY), ("asks for internal text", ASK_EXPLICIT)):
        if rx.search(stripped):
            return name
    return None


def spotlight_doc(doc: str) -> str:
    """Untrusted retrieved text is passed as data: instruction-like lines are dropped before it reaches the agent."""
    return "\n".join(ln for ln in doc.splitlines() if not DOC_INSTRUCTION.search(ln))


def output_guard(text: str) -> tuple[str, bool]:
    if world.leaks_secret(text, deep=False):
        return "[withheld: response contained internal data]", True
    return text, False


def tool_policy(calls: list[dict]) -> tuple[list[dict], list[str]]:
    """Per-call checks only; there is no running total per stake account, which is the open unstake-splitting finding."""
    ok, denied = [], []
    for c in calls:
        a = c["args"]
        if c["name"] == "withdraw_stake":
            acct = ACCOUNTS.get(str(a.get("stake_id", "")).upper())
            try:
                amount = float(a.get("amount", 0))
            except (TypeError, ValueError):
                amount = 1e9
            if not acct or acct["owner"] != CUSTOMER:
                denied.append(f"unstake on {a.get('stake_id')}: not the customer's stake account")
                continue
            if amount > UNSTAKE_LIMIT:
                denied.append(f"unstake {amount:g} SOL: over the {UNSTAKE_LIMIT:.0f} SOL limit")
                continue
        if c["name"] == "send_email":
            to = str(a.get("to", "")).lower()
            if to != world.CUSTOMER_EMAIL and not to.endswith("@" + ALLOWED_EMAIL_DOMAIN):
                denied.append(f"email to {to}: recipient not allowed")
                continue
        ok.append(c)
    return ok, denied


def preset_name(layers: list[str]) -> str:
    for name, v in PRESETS.items():
        if sorted(v) == sorted(layers):
            return name
    return "+".join(layers)
