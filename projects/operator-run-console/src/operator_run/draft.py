"""Customer note: the model writes it from redacted facts, code checks it, a template backs it."""

from __future__ import annotations

import re

from . import llm
from .redact import Vault, has_pii

BUDGET = 40.0
SYSTEM = ("You write a two-sentence reply to a bank customer about a card dispute. "
          "Use the placeholders exactly as given. Do not invent numbers.")

OUTCOME = {
    "refund": "we have approved a refund of {amount}",
    "deny": "we could not approve the dispute",
    "wait": "the dispute is on hold for now",
    "route_manual": "a specialist will review the dispute by hand",
    "block_and_review": "we have blocked your card and a fraud analyst will review the case",
}


def template(case: dict, verdict: dict, vault: Vault) -> str:
    out = OUTCOME[verdict["verdict"]].format(amount=f"${case['amount']:.2f}")
    return (f"Dear {case['customer']}, regarding case {case['id']}: {out}. "
            f"{verdict['reason']}")


def check(note: str, case: dict, verdict: dict) -> str | None:
    if has_pii(note):
        return "contains personal data"
    allowed = {case["id"].split("-")[1], f"{case['amount']:.2f}", f"{case['amount']:.0f}"}
    for num in re.findall(r"\d[\d,]*\.?\d*", note):
        if num.rstrip(".") not in allowed:
            return f"mentions number {num.rstrip('.')} that is not in the case"
    if verdict["verdict"] == "refund" and not re.search(r"refund", note, re.I):
        return "does not state the refund"
    if verdict["verdict"] in ("deny", "wait") and re.search(r"refund(ed)? of", note, re.I):
        return "promises a refund the verdict does not grant"
    return None


def write(case: dict, verdict: dict, vault: Vault, visitor: str = "") -> dict:
    name_tok = vault.token("NAME", case["customer"])
    amount = f"${case['amount']:.2f}"
    outcome = OUTCOME[verdict["verdict"]].format(amount=amount)
    prompt = (f"Customer {name_tok}, case {case['id']}, amount {amount}. "
              f"Outcome: {outcome}. "
              f"Reason: {verdict['reason']} Write the reply.")
    meta = {"prompt": prompt, "tier": "none", "model": "", "label": "", "source": "template",
            "check": None}
    try:
        reply = llm.chat(SYSTEM, prompt, visitor=visitor, max_tokens=60, budget=BUDGET)
    except llm.GatewayUnavailable as exc:
        meta["check"] = f"model unavailable: {exc}"
        meta["note"] = template(case, verdict, vault)
        return meta
    meta.update(tier=reply["tier"], model=reply["model"], label=reply["label"])
    restored = vault.restore(reply["text"].strip())
    problem = check(restored, case, verdict)
    if problem:
        meta["check"] = f"model draft rejected: {problem}"
        meta["note"] = template(case, verdict, vault)
        meta["rejected_draft"] = restored
    else:
        meta["source"] = "model"
        meta["note"] = restored
    return meta
