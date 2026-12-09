"""Asks the shared gateway model to write a report, then lets the checker decide what the member sees."""
from __future__ import annotations

from typing import Any

from . import llm
from .checker import check, summarize
from .data import members
from .writers import write

SYSTEM = ("You write a short plain-language summary of one blood test for a member. Use only the numbers in the table. "
          "Mention every out-of-range marker with its value, unit, reference range and change since the previous draw. "
          "Say when a result is close to the edge of its range. Never diagnose and never predict. Maximum 6 sentences.")


def panel_table(panel: dict[str, Any]) -> str:
    rows = ["marker | value | unit | range | previous | status"]
    for m in panel.values():
        rows.append(f"{m['name']} | {m['value']:g} | {m['unit']} | {m['low']:g}-{m['high']:g} | {m['prior']:g} | {m['status']}")
    return "\n".join(rows)


def run(member_id: str, visitor: str = "") -> dict[str, Any]:
    mem = members()[member_id]
    safe = write("v2-grounded", mem["panel"])
    try:
        reply = llm.chat(SYSTEM, panel_table(mem["panel"]), visitor, max_tokens=320)
    except llm.LimitReached:
        return {"model_text": None, "source": "daily free-model limit reached", "findings": [], "shipped": safe, "shipped_source": "checked template"}
    if reply is None:
        return {"model_text": None, "source": llm.source_label(None), "findings": [], "shipped": safe, "shipped_source": "checked template"}
    found = check(reply.text, mem["panel"])
    return {"model_text": reply.text, "source": llm.source_label(reply), "findings": found, "counts": summarize(found),
            "shipped": reply.text if not found else safe,
            "shipped_source": "model text (all checks passed)" if not found else "checked template (model text blocked)"}
