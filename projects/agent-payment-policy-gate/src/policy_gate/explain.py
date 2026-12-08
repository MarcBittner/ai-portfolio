from __future__ import annotations

import re

from . import llm


def facts(entry: dict) -> str:
    i, ev = entry["intent"], entry["evaluation"]
    lines = [f"Agent {i['agent_id']} asked to pay {i['counterparty']} {i['amount_cents'] / 100:,.2f} USDC. Verdict: {ev['verdict']}."]
    lines += [f"{r['rule']}: {r['result']} - {r['detail']}" for r in ev["rules"] if r["result"] in ("deny", "hold")]
    return "\n".join(lines)


def template(entry: dict) -> str:
    ev = entry["evaluation"]
    bad = [r for r in ev["rules"] if r["result"] in ("deny", "hold")]
    if ev["verdict"] == "allow":
        return "Allowed: every rule passed, so the payment was executed."
    head = "Blocked before execution" if ev["verdict"] == "deny" else "Held for human approval"
    return f"{head}. " + " ".join(f"{r['rule']}: {r['detail']}." for r in bad)


def _nums(s: str) -> set[str]:
    return {x.replace(",", "").rstrip(".").lstrip("0") or "0" for x in re.findall(r"\d[\d,]*(?:\.\d+)?", s)}


def explain(entry: dict, visitor: str = "", use_llm: bool = False) -> dict:
    base = {"text": template(entry), "source": "deterministic template"}
    if not (use_llm and llm.enabled()):
        return base
    try:
        reply = llm.chat("You are a compliance assistant. In two short sentences, explain this payment decision to a "
                         "compliance officer using only the facts given. Do not add numbers.", facts(entry), visitor, max_tokens=90)
    except llm.LimitReached:
        return base | {"source": "deterministic template (free-model limit reached)"}
    if reply is None:
        return base | {"source": "deterministic template (no model answered)"}
    allowed = _nums(facts(entry))
    words = {"allow": "allow", "deny": "block|den|reject|refus", "hold": "hold|approv|human|review"}[entry["evaluation"]["verdict"]]
    if not _nums(reply.text) <= allowed or not re.search(words, reply.text, re.I) or len(reply.text) > 500:
        return base | {"source": "deterministic template (model wording rejected: it did not match the recorded facts)"}
    return {"text": reply.text, "source": llm.source_label(reply)}
