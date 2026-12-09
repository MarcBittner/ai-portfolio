"""Column mapping: who proposes (model or name heuristic) and who decides (validate)."""

from __future__ import annotations

import re

from . import llm
from .ops import ALLOWED, FIELDS, OPS

MIN_PARSE_RATE = 0.98

ALIASES = {
    "trade_id": ("tradeid", "execref", "executionid", "refno", "id"),
    "trade_date": ("tradedate", "tradedt", "date", "tdate"),
    "symbol": ("ticker", "symbol", "instrument", "security"),
    "side": ("side", "bs", "direction", "buysell"),
    "quantity": ("quantity", "shares", "qty", "size"),
    "price": ("price", "pxusd", "px", "fillprice"),
}


def best_op(field: str, values: list[str]) -> tuple[str, float]:
    scored = [(sum(OPS[o](v) is not None for v in values) / max(len(values), 1), o)
              for o in ALLOWED[field]]
    rate, op = max(scored, key=lambda s: s[0])
    return op, rate


def heuristic(header: list[str], rows: list[dict]) -> dict:
    norm = {re.sub(r"[^a-z]", "", h.lower()): h for h in header}
    out = {}
    for field in FIELDS:
        col = next((norm[a] for a in ALIASES[field] if a in norm), None)
        if col:
            out[field] = {"column": col, "op": best_op(field, [r[col] for r in rows])[0]}
    return out


def validate(mapping: dict, rows: list[dict], header: list[str]) -> list[dict]:
    """One check per field, over every row, whoever proposed the mapping."""
    checks = []
    used: set[str] = set()
    for field in FIELDS:
        m = mapping.get(field)
        check = {"field": field, "column": None, "op": None, "parsed": 0.0, "ok": False,
                 "why": "no column mapped", "bad_example": None}
        if m:
            check.update(column=m.get("column"), op=m.get("op"))
            col, op = m.get("column"), m.get("op")
            if col not in header:
                check["why"] = f"column {col!r} does not exist"
            elif col in used:
                check["why"] = f"column {col!r} already used for another field"
            elif op not in ALLOWED[field]:
                check["why"] = f"operation {op!r} is not allowed for {field}"
            else:
                used.add(col)
                bad = [r[col] for r in rows if OPS[op](r[col]) is None]
                rate = 1 - len(bad) / max(len(rows), 1)
                check.update(parsed=round(rate, 4), ok=rate >= MIN_PARSE_RATE,
                             bad_example=bad[0] if bad else None)
                check["why"] = ("" if check["ok"]
                                else f"only {rate:.0%} of rows parse with {op}")
        checks.append(check)
    return checks


SYSTEM = (
    "You map columns of a CSV export onto a trade schema. Answer with exactly six lines, "
    "field=column|operation, and nothing else. Use column names exactly as written. "
    "Fields and allowed operations: trade_id (digits); trade_date (date_iso for 2026-03-05, "
    "date_mdy for 03/05/2026, date_dmy_dot for 05.03.26); symbol (symbol); side (side); "
    "quantity (number); price (number, or cents when the column is in cents)."
)


def prompt(header: list[str], rows: list[dict]) -> str:
    lines = ["Columns: " + " ; ".join(header)]
    lines += ["Row: " + " ; ".join(r[h] for h in header) for r in rows[:3]]
    return "\n".join(lines)[:1500]


def parse_reply(text: str) -> dict:
    out = {}
    for line in text.splitlines():
        m = re.match(r"\W*(\w+)\s*=\s*(.+?)\s*\|\s*(\w+)", line)
        if m and m.group(1) in FIELDS:
            out[m.group(1)] = {"column": m.group(2).strip("`'\" "), "op": m.group(3)}
    return out


def propose(header: list[str], rows: list[dict], use_model: bool, visitor: str = "") -> dict:
    """Model proposal checked field by field; a rejected field falls back to the heuristic."""
    base = heuristic(header, rows)
    result = {"source": "name heuristic", "tier": None, "label": "", "note": "",
              "rejected": [], "mapping": base}
    if use_model:
        try:
            r = llm.chat(SYSTEM, prompt(header, rows), visitor, max_tokens=120)
            proposed = parse_reply(r["text"])
            checks = validate(proposed, rows, header)
            good = {c["field"]: proposed[c["field"]] for c in checks if c["ok"]}
            result.update(
                tier=r["tier"], label=r["label"], mapping={**base, **good},
                source=f"model ({len(good)}/{len(FIELDS)} fields accepted)",
                rejected=[{"field": c["field"], "proposed": c["column"], "why": c["why"]}
                          for c in checks if not c["ok"]],
            )
        except llm.GatewayUnavailable as exc:
            result["note"] = f"model unavailable, name heuristic used: {exc}"[:200]
    result["checks"] = validate(result["mapping"], rows, header)
    return result
