"""The shared small model proposes values with quotes; code verifies each one."""

from __future__ import annotations

import json
import re

from mreq import llm
from mreq.extract import FIELDS, Rejected, verify_claim

SYSTEM = ("You extract satellite mission requirements. Reply with only a JSON array. Each item: "
          '{"field": one of the field names, "value": number, "doc": document id, "quote": the exact line copied from that document}. '
          "Never invent a value. Leave out fields the documents do not state.")


def prompt(docs: list[dict], keys: list[str]) -> str:
    names = ", ".join(f"{k} ({FIELDS[k][1]})" for k in keys)
    return f"Field names: {names}\n\n" + "\n\n".join(f"Document id: {d['id']}\n{d['text']}" for d in docs)


def parse(raw: str) -> list:
    # a reply cut off by the token limit still yields its complete items
    items = []
    for m in re.finditer(r"\{[^{}]*\}", raw):
        try:
            items.append(json.loads(m.group(0)))
        except json.JSONDecodeError:
            continue
    if not items:
        raise ValueError("the model reply holds no readable item")
    return items


def run(docs: list[dict], rules: dict, visitor: str = "") -> dict:
    # only the unsettled fields: the shared CPU model is slow, and these are the ones an engineer needs help with
    keys = [k for k, f in rules.items() if f["status"] != "confirmed"] or list(FIELDS)
    try:
        r = llm.chat(SYSTEM, prompt(docs, keys), visitor, max_tokens=220, timeout=90.0)
        claims = parse(r["text"])
    except (llm.GatewayUnavailable, ValueError) as exc:
        return {"used": False, "label": f"No usable model answer ({exc}). The rules extraction above stands."}
    accepted, rejected = [], []
    for c in claims:
        try:
            ok = verify_claim(docs, c)
        except Rejected as exc:
            rejected.append({"claim": c, "reason": str(exc)})
            continue
        ok["agrees"] = ok["value"] in rules[ok["field"]]["candidates"]
        accepted.append(ok)
    tier = f"{r['tier']}: {r['model']}" + (f" ({r['label']})" if r["label"] else "")
    return {"used": True, "label": f"Answered by {tier}. Code checked every quote against its document.",
            "accepted": accepted, "rejected": rejected}
