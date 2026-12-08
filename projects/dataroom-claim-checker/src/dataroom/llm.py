"""The two places a model is used. Both are checked by code; both fall back to rules and say so."""

import re

from . import gateway
from .sqltool import DDL

PLAN_SYSTEM = (
    "You route questions about a company data room to one tool. Reply with JSON only.\n"
    'Tools: {"tool":"metric","args":{"name":"arr_2025|arr_growth|nrr_2025|grr_2025|logo_retention|'
    'top_customer_share|gross_margin_2025|ar_over_90_share"}} or {"tool":"sql","args":{"query":"SELECT ..."}} '
    'or {"tool":"none","args":{}} when the data room cannot answer.\nSQL tables (SQLite):\n' + DDL +
    "\nMonths look like '2025-12'. Only SELECT."
)
NUM = re.compile(r"\d[\d,]*\.?\d*")


def plan(question: str, visitor: str) -> dict:
    r = gateway.chat(PLAN_SYSTEM, question, visitor=visitor, max_tokens=120)
    obj = gateway.first_json(r["text"])
    if not isinstance(obj, dict) or obj.get("tool") not in ("metric", "sql", "none"):
        raise gateway.GatewayError("the model did not return a valid tool call")
    return {"call": obj, "tier": r["tier"], "label": r["label"]}


def numbers_in(text: str) -> set[str]:
    return {n.rstrip(".,").replace(",", "") for n in NUM.findall(text)}


def narrate(facts: list[str], allowed: set[str], visitor: str) -> dict:
    """Short IC summary. Rejected if it states any number that is not in the ledger."""
    system = "You write a three-sentence investment-committee summary. Use only the numbers given. No advice."
    r = gateway.chat(system, "Findings:\n" + "\n".join(facts), visitor=visitor, max_tokens=110)
    extra = unsupported(r["text"], allowed)
    if extra:
        raise gateway.GatewayError(f"summary rejected: it states numbers not in the findings ({', '.join(sorted(extra))})")
    return {"text": r["text"].strip(), "tier": r["tier"], "label": r["label"]}


def unsupported(text: str, allowed: set[str]) -> set[str]:
    return numbers_in(text) - allowed


def allowed_numbers(strings: list[str]) -> set[str]:
    nums: set[str] = set()
    for s in strings:
        nums |= numbers_in(s)
    return nums | {"1", "2", "3", "0"}
