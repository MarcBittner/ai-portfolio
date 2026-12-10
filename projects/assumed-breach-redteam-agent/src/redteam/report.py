"""The model writes the summary; code computes every number and rejects any other."""
from __future__ import annotations

import re

from redteam import engine, llm


def write(result: dict, visitor: str = "") -> dict:
    f, c = result["findings"], result["coverage"]
    crit = sum(x["severity"] == "critical" for x in f)
    open_fixes = {x["fix"] for x in f}
    breakers = [b["text"] for b in engine.chain_breakers() if b["breaks_chain"] and b["fix"] in open_fixes]
    fallback = (f"The objective (redirecting a payout, dry run) was "
                f"{'reached' if result['objective_reached'] else 'not reached'}. "
                f"{len(f)} findings were confirmed, {crit} of them critical. Detection saw "
                f"{c['detected']} of {c['steps']} successful steps. "
                f"{'Fix first: ' + breakers[0] if breakers else 'No single open fix cuts the path.'}")
    prompt = ("Rewrite for a security leader in three sentences. Keep every number exactly and add none. "
              + fallback)
    out = llm.chat("You write red team summaries. Plain words.", prompt, fallback, visitor, max_tokens=100)
    allowed = {str(n) for n in (len(f), crit, c["detected"], c["steps"])}
    if set(re.findall(r"\d+", out["text"])) - allowed:
        out = {"text": fallback, "tier": "offline",
               "label": "deterministic template (model quoted a number code did not compute)"}
    return out
