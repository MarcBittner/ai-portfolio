"""Model steps. The model proposes a Spec as JSON and a one-sentence takeaway. Code validates
the Spec and checks that every number in the takeaway is in the result; on any failure the
rules planner or the code-written sentence is used and the reason is returned."""

from __future__ import annotations

import json
import re

from embedded_analytics import llm
from embedded_analytics.data import RAILS, REGIONS, STATUSES
from embedded_analytics.spec import DIMS, METRICS, Spec, SpecError, describe, validate

PLAN_SYSTEM = (
    "Turn a question about payment transfers into one JSON object and nothing else. Keys: "
    f"metric ({'|'.join(METRICS)}), group_by (null|{'|'.join(DIMS)}), filters (object, "
    f"{{}} unless the question names a status {'/'.join(STATUSES)}, rail {'/'.join(RAILS)} or "
    f"region {'/'.join(REGIONS)}), days (null unless the question gives a period), order "
    "(null|asc|desc), limit (null or integer). Example for 'transfers per region': "
    '{"metric":"count","group_by":"region","filters":{},"days":null,"order":null,"limit":null}')
SUMMARY_SYSTEM = ("Write one short sentence for a business user about the report below. Name "
                  "the top item and its number. Use only numbers that appear in the report.")
_NUM = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")


def _normalize(raw: object) -> object:
    if not isinstance(raw, dict):
        return raw
    out = {}
    for k, v in raw.items():
        if isinstance(v, str) and v.strip().lower() in ("null", "none", ""):
            v = None
        elif k in ("days", "limit") and isinstance(v, str) and v.strip().isdigit():
            v = int(v)
        out[k] = v
    return out


def model_plan(question: str, visitor: str) -> tuple[Spec | None, dict]:
    info = {"tier": None, "label": "", "error": None}
    try:
        r = llm.chat(PLAN_SYSTEM, question, visitor, max_tokens=60)
    except llm.GatewayUnavailable as exc:
        info["error"] = f"no model answered ({exc})"
        return None, info
    info.update(tier=r["tier"], label=r["label"])
    m = re.search(r"\{.*\}", r["text"], re.S)
    try:
        return validate(_normalize(json.loads(m.group(0)) if m else None)), info
    except (SpecError, json.JSONDecodeError) as exc:
        info["error"] = f"the model's plan was rejected: {exc}"
        return None, info


def table_text(spec: Spec, rows: list[dict]) -> str:
    return describe(spec) + "\n" + "\n".join(f"{r['group']}: {r['value']}" if "group" in r else f"{r['value']}"
                     for r in rows[:12])


def check_summary(text: str, rows: list[dict], title: str = "") -> str | None:
    allowed = {n.replace(",", "") for n in _NUM.findall(title)}
    allowed |= {n.replace(",", "") for r in rows
                for n in _NUM.findall(f"{r['value']:,.2f} {r['value']}")}
    allowed |= {n.replace(",", "") for r in rows for n in _NUM.findall(str(r.get("group", "")))}
    stray = [n for n in _NUM.findall(text) if n.replace(",", "").rstrip(".") not in allowed]
    if stray:
        return f"it stated a number that is not in the result ({stray[0]})"
    best = max(rows, key=lambda r: r["value"])
    if "group" in best and str(best["group"]).lower() not in text.lower():
        return f"it did not name the top item ({best['group']})"
    nums = {n.replace(",", "").rstrip(".") for n in _NUM.findall(text)}
    top = {f"{best['value']:.2f}", f"{best['value']:g}", f"{best['value']:.1f}", f"{best['value']:.0f}"}
    if not nums & top:
        return "it did not state the top value"
    return None


def model_summary(spec: Spec, rows: list[dict], visitor: str) -> tuple[str | None, dict]:
    info = {"tier": None, "label": "", "error": None}
    if not rows:
        return None, info
    try:
        r = llm.chat(SUMMARY_SYSTEM, table_text(spec, rows), visitor, max_tokens=60)
    except llm.GatewayUnavailable as exc:
        info["error"] = f"no model answered ({exc})"
        return None, info
    info.update(tier=r["tier"], label=r["label"])
    text = " ".join(r["text"].split())
    if bad := check_summary(text, rows, describe(spec)):
        info["error"] = f"the model's sentence was rejected: {bad}"
        return None, info
    return text, info
