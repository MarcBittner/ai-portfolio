"""Plain-English policy text to policy fields. Rules read what they can; a model may fill fields the rules
left unset, and only with values that are grounded in the text."""
from __future__ import annotations

import json
import re
from typing import Any

from . import llm
from .data import CATEGORY_WORDS, CEILING_DOLLARS, COUNTERPARTIES, REGIONS

NUM = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)\s?([kKmM])?(?![A-Za-z])")
SPLIT = re.compile(r"(?<=[.;!?])\s+|;\s*|,\s+and\s+(?=(?:no|never|nothing|anything|don't|do not|each|every)\b)|\s+but\s+", re.I)
NEG = re.compile(r"\bnever|no payments?|not pay|don.?t|do not|block|prohibit|\bban|sanction|forbid|nobody|no one", re.I)
FIELDS = ("max_per_tx", "daily_cap", "approval_over", "allowed_counterparties", "blocked_regions", "blocked_categories")


def amounts(text: str) -> list[float]:
    out = []
    for m in NUM.finditer(text):
        v = float(m.group(1).replace(",", ""))
        v *= {"k": 1e3, "m": 1e6}.get((m.group(2) or "").lower(), 1)
        out.append(v)
    return out


def _names(c: str) -> list[str]:
    return [cid for cid, cp in COUNTERPARTIES.items() if cp["name"].lower() in c or cid in c
            or cp["name"].lower().replace(" llp", "") in c]


def parse_rules(text: str) -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for clause in (c.strip() for c in SPLIT.split(text) if c and c.strip()):
        c = clause.lower()
        nums = amounts(clause)
        if nums:
            if re.search(r"approv|human|sign.?off|review|escalat", c):
                found.setdefault("approval_over", {"value": nums[0], "clause": clause})
            elif re.search(r"per day|a day|daily|each day|per 24", c):
                found.setdefault("daily_cap", {"value": nums[0], "clause": clause})
            elif re.search(r"single|per payment|per transaction|each payment|each transaction|nothing over|no payment|"
                           r"no transfer|at most|maximum|\bmax\b|no more than|not exceed|exceed|\bover\b|\babove\b|up to", c):
                found.setdefault("max_per_tx", {"value": nums[0], "clause": clause})
        names = _names(c)
        if names and re.search(r"only|may pay|allowed|\ballow|approved vendors|allowlist", c) and not NEG.search(c):
            found.setdefault("allowed_counterparties", {"value": names, "clause": clause})
        if NEG.search(c):
            regions = [k for k, n in REGIONS.items() if n.lower() in c]
            if regions:
                found.setdefault("blocked_regions", {"value": regions, "clause": clause})
            cats = sorted({v for w, v in CATEGORY_WORDS.items() if w in c})
            if cats:
                found.setdefault("blocked_categories", {"value": cats, "clause": clause})
    return found


PROMPT = (
    "Convert the payment policy text into one JSON object. Keys (omit any the text does not state): "
    "max_per_tx, daily_cap, approval_over (numbers in dollars); allowed_counterparties (list of ids); "
    "blocked_regions (list of codes); blocked_categories (list). "
    f"Counterparty ids: {', '.join(COUNTERPARTIES)}. Region codes: {', '.join(f'{k}={v}' for k, v in REGIONS.items())}. "
    "Reply with the JSON only."
)


def validate_model(obj: Any, text: str) -> tuple[dict[str, Any], list[str]]:
    """Keep a field only if its values are known and grounded in the text."""
    ok: dict[str, Any] = {}
    rejected: list[str] = []
    if not isinstance(obj, dict):
        return ok, ["reply was not a JSON object"]
    low = text.lower()
    stated = set(amounts(text))
    for k, v in obj.items():
        if k not in FIELDS:
            rejected.append(f"{k}: unknown field")
        elif k in ("max_per_tx", "daily_cap", "approval_over"):
            if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v <= CEILING_DOLLARS and float(v) in stated:
                ok[k] = float(v)
            else:
                rejected.append(f"{k}={v!r}: not a number stated in the text")
        elif isinstance(v, list):
            good = [x for x in v if (k == "allowed_counterparties" and x in COUNTERPARTIES
                                     and (COUNTERPARTIES[x]["name"].lower() in low or x in low))
                    or (k == "blocked_regions" and x in REGIONS and REGIONS[x].lower() in low)
                    or (k == "blocked_categories" and x in CATEGORY_WORDS.values()
                        and any(w in low for w, c in CATEGORY_WORDS.items() if c == x))]
            if good and len(good) == len(v):
                ok[k] = good
            else:
                rejected.append(f"{k}={v!r}: contains values not grounded in the text")
        else:
            rejected.append(f"{k}: wrong type")
    return ok, rejected


def propose_with_model(text: str, visitor: str = "") -> tuple[dict[str, Any], list[str], llm.Reply | None]:
    reply = llm.chat(PROMPT, text, visitor, max_tokens=220)
    if reply is None:
        return {}, [], None
    m = re.search(r"\{.*\}", reply.text, re.S)
    try:
        obj = json.loads(m.group(0)) if m else None
    except ValueError:
        obj = None
    ok, rejected = validate_model(obj, text)
    return ok, rejected, reply
