"""Plain-language payout explanation. The model only words facts the engine computed; any figure
that is not among them rejects the whole answer."""

from __future__ import annotations

import re
from decimal import Decimal

from . import llm

SYSTEM = (
    "Explain to a fund team member why their carry is this amount, in at most three short "
    "sentences. Use only the figures given, written exactly as given. Do not calculate."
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


def template(facts: list[str]) -> str:
    v = dict(f.split(": ", 1) for f in facts)
    return (
        f"The fund distributed {v['Total distributed']}. After investors took back capital and "
        f"their {v['Preferred return to investors']} preferred return on a {v['Waterfall']} basis, "
        f"carry came to {v['Total carry to the general partner']}. {v['Member']}'s share is "
        f"{v[SHARE]}: "
        f"{v['Vested and payable']} vested and {v['Held unvested']} still held."
    )


def explain(result: dict, alloc: dict, member: str, visitor: str = "") -> dict:
    facts = facts_for(result, alloc, member)
    reply = llm.chat(SYSTEM, "\n".join(facts), visitor=visitor, max_tokens=140)
    invented: list[str] = []
    if reply:
        invented = sorted(str(n) for n in figures(reply.text) - figures("\n".join(facts)))
    use_model = bool(reply) and not invented
    return {"text": reply.text if use_model else template(facts), "facts": facts,
            "invented": invented, "source": llm.source_label(reply, bool(invented))}
