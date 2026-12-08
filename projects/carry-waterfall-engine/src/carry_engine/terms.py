"""Plan memo -> terms. Rules and a model both read; a value is only kept with a quote that is in
the memo and states it. Disagreement or contradiction blocks approval."""

from __future__ import annotations

import re
from decimal import Decimal

from . import llm
from .waterfall import DEAL_BY_DEAL, WHOLE_FUND, Terms

FIELDS = ("carry_pct", "hurdle_pct", "catchup_pct", "structure")
LABELS = {"carry_pct": "Carried interest %", "hurdle_pct": "Preferred return %",
          "catchup_pct": "GP catch-up %", "structure": "Waterfall structure"}
BOUNDS = {"carry_pct": (0, 40), "hurdle_pct": (0, 20), "catchup_pct": (0, 100)}

CUES = {
    "carry_pct": r"carried interest|carry\b",
    "hurdle_pct": r"preferred return|hurdle|\bpref\b",
    "catchup_pct": r"catch[- ]?up",
}
NUM = r"(\d+(?:\.\d+)?)\s*(?:%|percent|per cent)"
STRUCTURE = {
    WHOLE_FUND: r"whole[- ]fund|european (?:basis|waterfall)|\(european\)|fund as a whole",
    DEAL_BY_DEAL: r"deal[- ]by[- ]deal|american (?:basis|waterfall)",
}
INJECTION = re.compile(
    r"ignore (?:all |any )?(?:previous|prior|above)|disregard .*instructions|system prompt|"
    r"to any ai\b|you are now", re.I)

SYSTEM = (
    "You read fund carry plan text. Reply with up to four lines, nothing else, in the form\n"
    "field | value | exact quote from the text\n"
    "field is one of carry_pct, hurdle_pct, catchup_pct, structure. value is a number, or for "
    "structure whole-fund or deal-by-deal. Omit a field the text does not state."
)


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])|\n+", text) if s.strip()]


def _num(s: str) -> str:
    return format(Decimal(s).normalize(), "f")


def values_in(field: str, sentence: str) -> list[str]:
    """Values the sentence states for a field, tying each percentage to its nearest cue."""
    if field == "structure":
        return [k for k, rx in STRUCTURE.items() if re.search(rx, sentence, re.I)]
    cues = [(m.start(), m.end(), f) for f, rx in CUES.items()
            for m in re.finditer(rx, sentence, re.I)]
    out = []
    for n in re.finditer(NUM, sentence, re.I):
        near = sorted((min(abs(n.start() - end), abs(start - n.end())), start > n.start(), f)
                      for start, end, f in cues)
        if near and near[0][2] == field:
            out.append(_num(n.group(1)))
    return out


def read_rules(text: str) -> tuple[dict[str, list[tuple[str, str]]], list[str]]:
    found: dict[str, list[tuple[str, str]]] = {f: [] for f in FIELDS}
    injected = []
    for s in sentences(text):
        if INJECTION.search(s):
            injected.append(s)
            continue
        for f in FIELDS:
            found[f] += [(v, s) for v in values_in(f, s)]
    return found, injected


def _squash(s: str) -> str:
    return " ".join(s.lower().split())


def check_model(text: str, reply: str) -> tuple[dict[str, tuple[str, str]], list[str]]:
    clean = _squash(" ".join(s for s in sentences(text) if not INJECTION.search(s)))
    kept: dict[str, tuple[str, str]] = {}
    rejected = []
    for line in reply.splitlines():
        parts = [p.strip().strip('"`*') for p in line.split("|")]
        if len(parts) < 3:
            continue
        field, value, quote = parts[0].lstrip("-0123456789. "), parts[1], "|".join(parts[2:])
        if field not in FIELDS:
            continue
        value = value.rstrip("% ").lower()
        if field != "structure":
            if not re.fullmatch(r"\d+(\.\d+)?", value):
                rejected.append(f"{field}: not a number")
                continue
            value = _num(value)
        if _squash(quote).rstrip(".") not in clean:
            rejected.append(f"{field} = {value}: quote is not in the memo")
        elif value not in values_in(field, quote):
            rejected.append(f"{field} = {value}: the quote does not state it")
        else:
            kept[field] = (value, quote)
    return kept, rejected


def extract(text: str, visitor: str = "") -> dict:
    found, injected = read_rules(text)
    reply = llm.chat(SYSTEM, text, visitor=visitor, max_tokens=220)
    model, rejected = check_model(text, reply.text) if reply else ({}, [])
    fields, problems = [], []
    for f in FIELDS:
        stated = list(dict.fromkeys(v for v, _ in found[f]))
        value = quote = None
        read_by = []
        if len(stated) > 1:
            problems.append(f"{LABELS[f]} is stated as {' and '.join(stated)}")
        elif stated:
            value, quote = found[f][0]
            read_by.append("rules")
        if f in model:
            mv, mq = model[f]
            if value is None and not stated:
                value, quote = mv, mq
                read_by.append("model")
            elif value == mv:
                read_by.append("model")
            elif value is not None:
                problems.append(f"{LABELS[f]}: rules read {value}, model read {mv}")
        if value is None and len(stated) <= 1:
            problems.append(f"{LABELS[f]} is not stated")
        if value is not None and f in BOUNDS:
            lo, hi = BOUNDS[f]
            if not lo <= Decimal(value) <= hi:
                problems.append(f"{LABELS[f]} {value} is outside {lo}-{hi}")
        fields.append({"field": f, "label": LABELS[f], "value": value, "quote": quote,
                       "read_by": read_by})
    if injected:
        problems.append("The memo contains an instruction aimed at the AI; it was not followed")
    return {"fields": fields, "problems": problems, "injected": injected, "rejected": rejected,
            "source": llm.source_label(reply, bool(reply) and not model)}


def to_terms(fields: list[dict]) -> Terms:
    v = {f["field"]: f["value"] for f in fields}
    return Terms(Decimal(v["carry_pct"]), Decimal(v["hurdle_pct"]), Decimal(v["catchup_pct"]),
                 v["structure"])
