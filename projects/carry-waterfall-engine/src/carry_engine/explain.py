"""Plain-language payout explanation. The model only rewords the engine's explanation; an invented
figure, or dollar amounts that differ from it in content or order or a lost waterfall basis, reject the whole answer."""

from __future__ import annotations

import re
from decimal import Decimal

from . import llm

SYSTEM = (
    "Lightly reword the three sentences for a fund team member. Return exactly three sentences. "
    "Every dollar amount in the input must appear in your answer, unchanged and in the same order. "
    "Keep the term whole-fund or deal-by-deal as written."
)


SHARE = "This member's share of that carry"


def money(cents: int) -> str:
    return f"${Decimal(cents) / 100:,.2f}"


def facts_for(result: dict, alloc: dict, member: str) -> list[str]:
    t = result["terms"]
    h = alloc["members"][member]
    return [
        f"Member: {member}",
        f"Carried interest rate: {t['carry_pct']}%",
        f"Preferred return to investors: {t['hurdle_pct']}%",
        f"Waterfall: {t['structure']}",
        f"Total distributed: {money(sum(r['cents'] for r in result['distributions']))}",
        f"Total carry to the general partner: {money(result['gp_total'])}",
        f"{SHARE}: {money(h['awarded'])}",
        f"Vested and payable: {money(h['vested'])}",
        f"Held unvested: {money(h['unvested'])}",
    ]


def figures(text: str) -> set[Decimal]:
    return {Decimal(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def amounts(text: str) -> list[Decimal]:
    return [Decimal(n.replace(",", "")) for n in re.findall(r"\$(\d[\d,]*(?:\.\d+)?)", text)]


def template(facts: list[str]) -> str:
    v = dict(f.split(": ", 1) for f in facts)
    return (
        f"The fund distributed {v['Total distributed']}.\nAfter investors took back capital and "
        f"their {v['Preferred return to investors']} preferred return on a {v['Waterfall']} basis, "
        f"carry came to {v['Total carry to the general partner']}.\n{v['Member']}'s share is "
        f"{v[SHARE]}: "
        f"{v['Vested and payable']} vested and {v['Held unvested']} still held."
    )


def explain(result: dict, alloc: dict, member: str, visitor: str = "") -> dict:
    facts = facts_for(result, alloc, member)
    computed = template(facts)
    reply = llm.chat(SYSTEM, computed, visitor=visitor, max_tokens=180)
    invented: list[str] = []
    misstated = False
    if reply:
        invented = sorted(str(n) for n in figures(reply.text) - figures("\n".join(facts)))
        misstated = (amounts(reply.text) != amounts(computed)
                     or result["terms"]["structure"] not in reply.text.lower())
    rejected = bool(invented) or misstated
    return {"text": reply.text if reply and not rejected else computed, "facts": facts,
            "invented": invented, "misstated": misstated,
            "source": llm.source_label(reply, rejected)}
