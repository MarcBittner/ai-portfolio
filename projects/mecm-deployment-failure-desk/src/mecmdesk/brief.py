"""Change record for a fix. A model may word the summary; code writes the facts and rejects a summary that drifts."""

import re

from mecmdesk import gateway
from mecmdesk import sitedata as sd

SYSTEM = ("You write the summary of an IT change request for a hospital endpoint team. Use only the facts given. "
          "Three short plain sentences: what is broken, who is affected, what will change. No new numbers, names or codes.")


def facts(cause: dict) -> str:
    return (f"Problem: {cause['title']}. Error code: {cause['code']}. Affected PCs: {len(cause['affected'])}, "
            f"first {cause['affected'][0]}. Fix script: {cause['script']}. Risk: {cause['risk']}")


def template(cause: dict) -> str:
    n = len(cause["affected"])
    return (f"{cause['title']} ({cause['code']}). {n} {'PC is' if n == 1 else 'PCs are'} affected. "
            f"We will run {cause['script']} after approval.")


def record(cause: dict, summary: str) -> str:
    return "\n".join([
        f"CHANGE REQUEST: {cause['title']}",
        f"Summary: {summary}",
        f"Scope: {len(cause['affected'])} device(s) in site {sd.SITE_CODE}",
        f"Risk: {cause['risk']}",
        f"Implementation: {cause['script']} (run with -WhatIf first)",
        "Verification: re-run the delivery chain for an affected PC and check deployment status after the next scan",
        f"Backout: {cause['rollback']}",
    ])


def guard(text: str, cause: dict) -> list[str]:
    """Reasons a model summary is rejected; empty means it is used."""
    known = facts(cause)
    reasons = []
    if not text.strip():
        return ["the model returned nothing"]
    codes = set(re.findall(r"0x[0-9a-fA-F]{8}", text)) - set(re.findall(r"0x[0-9a-fA-F]{8}", known))
    if codes:
        reasons.append(f"cites an error code not in the evidence: {sorted(codes)}")
    names = set(re.findall(r"\b(?:[A-Z]{3}-[A-Z]{2,3}-\d{4}|(?:DP|SUP|MP)-?[A-Z]*\d{2})\b", text))
    stray_names = [n for n in names if n not in known and n not in cause["affected"]]
    if stray_names:
        reasons.append(f"names a system not in the evidence: {sorted(stray_names)}")
    strip = re.compile(r"0x[0-9a-fA-F]{8}|\b[A-Z]+-[A-Z]*-?\d+\b|\b[A-Z]+\d+\b")
    stray = set(re.findall(r"\d+", strip.sub("", text))) - set(re.findall(r"\d+", strip.sub("", known)))
    if stray:
        reasons.append(f"states a number not in the evidence: {sorted(stray)}")
    if len(text) > 700:
        reasons.append("is too long for a change summary")
    return reasons


def draft(cause: dict, use_model: bool, visitor: str) -> dict:
    out = {"source": "template", "label": "Written from the evidence by code, no model", "rejected": []}
    summary = template(cause)
    if use_model:
        try:
            text, tier, label = gateway.chat(SYSTEM, facts(cause), visitor=visitor, max_tokens=160)
            reasons = guard(text, cause)
            if reasons:
                out.update(label=f"Model draft rejected ({label or tier}); code's summary used", rejected=reasons)
            else:
                summary = text.strip()
                out.update(source="model", label=f"Summary by model: {label or tier}")
        except gateway.GatewayError as e:
            out["label"] = f"Model unavailable ({e}); code's summary used"
    out["text"] = record(cause, summary)
    return out
