"""Code decides, model narrates: a finding's wording comes from the model only if every
number in it appears in the finding's facts; otherwise the template text is shown."""

from __future__ import annotations

import re

from feedlab import llm

SYSTEM = ("You are an on-call engineer for a market-data feed. Write two short sentences for a "
          "customer-facing status note about this data fault. Use only the facts and numbers "
          "given. Say what was wrong and what a subscriber should do.")
ACTION = {
    "crossed_quote": "drop quotes where bid is above ask and re-request the symbol snapshot",
    "price_spike": "hold the print until a second venue confirms it",
    "silent_symbol": "treat the symbol as stale and replay from the last sequence received",
    "duplicate_seq": "de-duplicate on sequence number",
    "out_of_order_time": "order by sequence number, not by timestamp",
}
_NUM = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")


def facts_text(f: dict) -> str:
    kv = ", ".join(f"{k}={v}" for k, v in f["facts"].items())
    kind = f["kind"].replace("_", " ")
    return f"Fault {kind} on {f['sym']} at seq {f['seq']}. {f['detail']}. ({kv})"


def template(f: dict) -> str:
    return f"{f['sym']}: {f['detail']} (seq {f['seq']}). Subscribers should {ACTION[f['kind']]}."


def check(text: str, f: dict) -> str | None:
    allowed = set(_NUM.findall(facts_text(f))) | {"1", "2"}
    stray = [n for n in _NUM.findall(text) if n not in allowed]
    if stray:
        return f"it stated a number that is not in the facts ({stray[0]})"
    if f["sym"] not in text:
        return f"it never named the symbol {f['sym']}"
    return None


def explain(f: dict, visitor: str = "") -> dict:
    base = {"template": template(f)}
    try:
        r = llm.chat(SYSTEM, facts_text(f), visitor=visitor, max_tokens=70)
    except llm.GatewayUnavailable as exc:
        return {**base, "text": base["template"], "source": "template",
                "why": f"model unavailable: {exc}"}
    problem = check(r["text"], f)
    if problem:
        return {**base, "text": base["template"], "source": "template",
                "why": f"model draft rejected: {problem}", "tier": r["tier"]}
    return {**base, "text": r["text"].strip(), "source": f"model ({r['tier']})", "tier": r["tier"],
            "label": r["label"]}
