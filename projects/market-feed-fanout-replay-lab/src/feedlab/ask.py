"""Plain English to a feed query. The model proposes a JSON spec; code validates it
against a closed schema and the symbol list, cross-checks it with a rule parser, and
only code executes it. An order request or an unknown symbol is refused, never run."""

from __future__ import annotations

import json
import math
import re

from pydantic import BaseModel, ValidationError, field_validator

from feedlab import llm
from feedlab.ticks import SYMBOLS

METRICS = ("last", "max", "min", "avg", "count", "vwap")
FIELDS = ("last", "bid", "ask", "spread", "size")
ORDER_WORDS = {"buy", "sell", "place", "order", "cancel", "delete", "trade", "short", "purchase"}
NOT_SYMBOLS = {"VWAP", "SEQ", "AND", "THE", "FOR", "ALL", "ANY", "TICKS", "LAST", "BID", "ASK"}

SYSTEM = (
    "You turn a question about a market-data feed into one JSON object and nothing else. "
    f"Keys: metric one of {list(METRICS)}; field one of {list(FIELDS)}; symbols a list from "
    f"{SYMBOLS} (empty list means all); from_seq and to_seq integers or null; last_n integer or "
    "null. If the question asks to place, change or cancel an order, answer "
    '{"refuse": "order"}. Example: "highest bid for ACME in the last 100 ticks" gives '
    '{"metric":"max","field":"bid","symbols":["ACME"],"from_seq":null,"to_seq":null,'
    '"last_n":100}. Output the flat object only.')


class Spec(BaseModel):
    metric: str
    field: str = "last"
    symbols: list[str] = []
    from_seq: int | None = None
    to_seq: int | None = None
    last_n: int | None = None

    @field_validator("metric")
    @classmethod
    def _metric(cls, v: str) -> str:
        if v not in METRICS:
            raise ValueError(f"metric {v!r} is not allowed")
        return v

    @field_validator("field", mode="before")
    @classmethod
    def _field(cls, v: str | None) -> str:
        if v in ("", None):
            return "last"
        if v not in FIELDS:
            raise ValueError(f"field {v!r} is not allowed")
        return v

    @field_validator("symbols")
    @classmethod
    def _symbols(cls, v: list[str]) -> list[str]:
        bad = [s for s in v if s not in SYMBOLS]
        if bad:
            raise ValueError(f"unknown symbol {bad[0]}")
        return v

    @field_validator("from_seq", "to_seq", "last_n")
    @classmethod
    def _pos(cls, v: int | None) -> int | None:
        if v is not None and v < 0:
            raise ValueError("must not be negative")
        return v


def _num(s: str) -> int:
    return int(s.replace(",", ""))


def rules(question: str) -> dict:
    """Returns {"spec": Spec-dict} , {"refuse": reason} or {"unread": True}."""
    q = question.strip()
    low = q.lower()
    words = set(re.findall(r"[a-z]+", low))
    if words & ORDER_WORDS:
        return {"refuse": "This feed is read-only: orders cannot be placed, changed or "
                          "cancelled here."}
    caps = [w for w in re.findall(r"\b[A-Z]{3,5}\b", q) if w not in NOT_SYMBOLS]
    unknown = [w for w in caps if w not in SYMBOLS]
    if unknown:
        return {"refuse": f"{unknown[0]} is not a symbol on this feed ({', '.join(SYMBOLS)})."}
    symbols = [w for w in caps if w in SYMBOLS]
    metric = None
    if "vwap" in low:
        metric = "vwap"
    elif re.search(r"how many|count|number of", low):
        metric = "count"
    elif re.search(r"highest|\bmax|\bhigh\b|peak", low):
        metric = "max"
    elif re.search(r"lowest|\bmin|\blow\b", low):
        metric = "min"
    elif re.search(r"average|\bavg|\bmean", low):
        metric = "avg"
    elif re.search(r"latest|current|most recent|last (?:price|quote|trade)", low):
        metric = "last"
    if metric is None:
        return {"unread": True}
    field = "last"
    for f in ("spread", "bid", "ask", "size"):
        if f in words:
            field = f
            break
    if "volume" in words:
        field = "size"
    spec = {"metric": metric, "field": field, "symbols": symbols, "from_seq": None,
            "to_seq": None, "last_n": None}
    if m := re.search(r"between (?:seq(?:uence)? )?([\d,]+) and (?:seq(?:uence)? )?([\d,]+)", low):
        spec["from_seq"], spec["to_seq"] = _num(m.group(1)), _num(m.group(2))
    elif m := re.search(r"(?:last|past) ([\d,]+) ticks", low):
        spec["last_n"] = _num(m.group(1))
    elif m := re.search(r"(?:after|since|from) seq(?:uence)? ([\d,]+)", low):
        spec["from_seq"] = _num(m.group(1))
    elif m := re.search(r"(?:before|until|up to) seq(?:uence)? ([\d,]+)", low):
        spec["to_seq"] = _num(m.group(1))
    return {"spec": spec}


def execute(spec: Spec, ticks: list[dict]) -> dict:
    rows = ticks
    if spec.symbols:
        rows = [t for t in rows if t["sym"] in spec.symbols]
    if spec.last_n:
        rows = rows[-spec.last_n:]
    if spec.from_seq is not None:
        rows = [t for t in rows if t["seq"] >= spec.from_seq]
    if spec.to_seq is not None:
        rows = [t for t in rows if t["seq"] <= spec.to_seq]
    if not rows:
        return {"value": None, "rows": 0, "note": "no ticks match that window"}

    def val(t: dict) -> float:
        return t["ask"] - t["bid"] if spec.field == "spread" else t[spec.field]

    ev = {"first_seq": rows[0]["seq"], "last_seq": rows[-1]["seq"]}
    if spec.metric == "count":
        return {"value": len(rows), "rows": len(rows), **ev}
    if spec.metric == "last":
        return {"value": round(val(rows[-1]), 4), "rows": len(rows), **ev,
                "at_seq": rows[-1]["seq"]}
    if spec.metric in ("max", "min"):
        pick = (max if spec.metric == "max" else min)(rows, key=val)
        return {"value": round(val(pick), 4), "rows": len(rows), **ev, "at_seq": pick["seq"]}
    if spec.metric == "avg":
        return {"value": round(math.fsum(val(t) for t in rows) / len(rows), 4),
                "rows": len(rows), **ev}
    notional = math.fsum(t["last"] * t["size"] for t in rows)
    return {"value": round(notional / sum(t["size"] for t in rows), 4), "rows": len(rows), **ev}


def _extract_json(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
    except ValueError:
        return None
    return obj if isinstance(obj, dict) else None


def propose(question: str, visitor: str = "") -> dict:
    try:
        r = llm.chat(SYSTEM, question, visitor=visitor, max_tokens=90)
    except llm.GatewayUnavailable as exc:
        return {"error": str(exc)}
    obj = _extract_json(r["text"])
    meta = {"tier": r["tier"], "model": r["model"], "label": r["label"], "raw": r["text"][:400]}
    if obj is None:
        return {**meta, "error": "the reply was not JSON"}
    if "refuse" in obj:
        return {**meta, "refuse": True}
    try:
        return {**meta, "spec": Spec(**obj).model_dump()}
    except (ValidationError, TypeError) as exc:
        first = exc.errors()[0]["msg"] if isinstance(exc, ValidationError) else str(exc)
        return {**meta, "error": f"the proposed query failed validation: {first}"}


def answer(question: str, ticks: list[dict], use_model: bool = True, visitor: str = "") -> dict:
    rule = rules(question)
    out: dict = {"question": question, "rule_reading": rule}
    if "refuse" in rule:
        return {**out, "status": "refused", "reason": rule["refuse"], "read_by": "rules"}
    model = propose(question, visitor) if use_model else {"error": "model switched off"}
    out["model_reading"] = model
    spec, read_by, note = None, None, ""
    if model.get("refuse"):
        return {**out, "status": "refused", "read_by": f"model ({model['tier']})",
                "reason": "The model judged this an order request; the feed is read-only."}
    if "spec" in model and "spec" in rule:
        if model["spec"] == rule["spec"]:
            spec, read_by, note = model["spec"], f"model ({model['tier']}), rules agree", ""
        else:
            spec, read_by = rule["spec"], "rules"
            note = "The model proposed a different query; the rule reading is shown."
    elif "spec" in model:
        spec, read_by = model["spec"], f"model ({model['tier']}), rules could not read it"
    elif "spec" in rule:
        spec, read_by = rule["spec"], "rules"
        note = "Rule reading used; the model did not supply a valid query."
    if spec is None:
        return {**out, "status": "unread", "read_by": "none",
                "reason": "Neither the model nor the rules produced a valid query."}
    result = execute(Spec(**spec), ticks)
    return {**out, "status": "answered", "spec": spec, "read_by": read_by, "note": note,
            "result": result}
