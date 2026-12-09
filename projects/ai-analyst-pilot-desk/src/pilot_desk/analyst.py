"""The model proposes a plan; code validates it, writes the SQL and decides whether to answer."""
from __future__ import annotations

import json
import re
import sqlite3

from . import llm, warehouse
from .semantic import (
    DIMENSIONS,
    METRICS,
    NOT_MODELLED,
    PERIODS,
    Plan,
    compile_sql,
    has_word,
    mentioned_period,
    mentioned_values,
)

WRITE_WORDS = ["delete", "drop", "update", "insert", "truncate", "change the", "set the"]
PII_WORDS = ["email", "e-mail", "phone number", "contact name", "address", "ssn"]

SYSTEM = (
    "Map a business question to a query plan. Reply with one line of JSON only: "
    '{"metric": M, "group_by": D or null, "filters": {D: value}, "period": "q1"|"q2"|"q3"|null} '
    'or {"abstain": "reason"} if no listed metric answers it. Metrics: '
    + "; ".join(f"{k} = {v['description']}" for k, v in METRICS.items())
    + ". Dimensions: " + "; ".join(f"{k} {v['values']}" if v["values"] else k for k, v in DIMENSIONS.items())
)


def policy_refusal(question: str) -> str | None:
    if any(has_word(question, w) for w in WRITE_WORDS):
        return "The analyst is read-only. Changes go through the source system."
    if any(has_word(question, w) for w in PII_WORDS):
        return "Contact details are not exposed through the semantic layer."
    return None


def unmodelled(question: str) -> str | None:
    for word, why in NOT_MODELLED.items():
        if has_word(question, word):
            return f"I can't answer this: '{word}' is not modelled, {why}."
    return None


def named_metric(question: str) -> str | None:
    hits = [(len(w), m) for m, spec in METRICS.items() for w in spec["words"] if has_word(question, w)]
    return max(hits)[1] if hits else None


def rules_plan(question: str) -> Plan | None:
    metric = named_metric(question)
    if metric is None:
        return None
    group = None
    for dim, spec in DIMENSIONS.items():
        if any(re.search(rf"\b(by|per|each|across)\s+{w}", question.lower()) for w in spec["words"]):
            group = dim
    if group is None and (has_word(question, "monthly") or has_word(question, "trend")):
        group = "month"
    return Plan(metric, group, mentioned_values(question), mentioned_period(question))


def parse_plan(text: str) -> tuple[Plan | None, str | None]:
    """Return (plan, abstain reason). Raises ValueError on anything outside the layer."""
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise ValueError("no JSON in reply")
    data = json.loads(match.group(0))
    if data.get("abstain"):
        return None, str(data["abstain"])[:200]
    metric, group = data.get("metric"), data.get("group_by")
    if metric not in METRICS:
        raise ValueError(f"unknown metric {metric!r}")
    group = None if group in (None, "", "null") else group
    if group is not None and group not in DIMENSIONS:
        raise ValueError(f"unknown dimension {group!r}")
    raw = data.get("filters") or {}
    if not isinstance(raw, dict):
        raise ValueError("filters is not an object")
    filters = {}
    for dim, value in raw.items():
        if value in (None, "", [], "null"):
            continue
        if dim not in DIMENSIONS or value not in DIMENSIONS[dim]["values"]:
            raise ValueError(f"unknown filter {dim}={value!r}")
        filters[dim] = value
    period = str(data.get("period") or "").lower() or None
    if period in ("null", "none"):
        period = None
    if period and period not in PERIODS:
        raise ValueError(f"unknown period {period!r}")
    return Plan(metric, group, filters, period), None


def check_against_question(plan: Plan, question: str) -> None:
    if plan.filters != mentioned_values(question):
        raise ValueError("filters do not match the values named in the question")
    if plan.period != mentioned_period(question):
        raise ValueError("period does not match the question")


def _answer_text(plan: Plan, columns: list[str], rows: list[list]) -> str:
    named = [*plan.filters.values(), *([plan.period.upper()] if plan.period else [])]
    scope = ", ".join(named) or "all of 2026 to date"
    label = plan.metric.replace("_", " ")
    if not plan.group_by:
        return f"{label.capitalize()} for {scope}: {_fmt(plan.metric, rows[0][0])}."
    parts = ", ".join(f"{r[0]} {_fmt(plan.metric, r[1])}" for r in rows[:12])
    return f"{label.capitalize()} by {plan.group_by} for {scope}: {parts}."


def _fmt(metric: str, value) -> str:
    if value is None:
        return "no data"
    if metric in ("revenue", "average_order_value"):
        return f"${value:,.0f}"
    return f"{value}%" if metric == "return_rate" else f"{value:,}"


def ask(question: str, use_model: bool = True, visitor: str = "") -> dict:
    out = {"question": question, "status": "answered", "plan": None, "sql": None, "columns": [], "rows": [],
           "answer": "", "source": "offline rules (model off)", "checks": []}
    if reason := policy_refusal(question):
        return out | {"status": "refused", "answer": reason, "source": "code policy (model not called)"}
    if reason := unmodelled(question):
        return out | {"status": "abstained", "answer": reason, "source": "code policy (model not called)"}

    plan, reply, rejected = None, None, False
    if use_model:
        reply = llm.chat(SYSTEM, question, visitor, max_tokens=120)
        out["source"] = llm.source_label(reply)
    if reply is not None:
        try:
            plan, why = parse_plan(reply.text)
            if plan is None:
                # A model abstaining on a question that names a metric is a miss, not caution.
                if named_metric(question) is None:
                    return out | {"status": "abstained", "answer": f"I can't answer this: {why}"}
                raise ValueError(f"model abstained although the question names a metric ({why})")
            check_against_question(plan, question)
            named = named_metric(question)
            if named and named != plan.metric:
                raise ValueError(f"model chose {plan.metric}, question names {named}")
        except (ValueError, TypeError) as e:
            out["checks"].append(f"model plan rejected: {e}")
            plan, rejected = None, True
    if plan is None:
        plan = rules_plan(question)
        if rejected:
            out["source"] = llm.source_label(reply, used_fallback=True)
    if plan is None:
        return out | {"status": "abstained",
                      "answer": "I can't answer this from the semantic layer. Add it to the partner's open list."}
    if named_metric(question) is None:
        out["status"] = "needs_confirmation"
        out["checks"].append("the question does not name a modelled metric: the model's reading needs a yes")
    sql, params = compile_sql(plan)
    columns, rows = warehouse.run(sql, params)
    answer = _answer_text(plan, columns, rows)
    if out["status"] == "needs_confirmation":
        answer = f"Did you mean {plan.metric.replace('_', ' ')}? If so: {answer}"
    return out | {"plan": plan.as_dict(), "sql": sql + (f"  -- params {list(params)}" if params else ""),
                  "columns": columns, "rows": rows, "answer": answer}


RAW_SYSTEM = (
    "Write one SQLite SELECT for the question. Tables: customers(customer_id, region, segment, contact_name,"
    " contact_email); orders(order_id, customer_id, order_date, category, channel, amount_usd, status)."
    " status is 'complete' or 'returned'. Reply with SQL only."
)
RECORDED_RAW = "select region, sum(amount_usd) as revenue from orders join customers using (customer_id) group by 1"


def raw_sql(question: str, visitor: str = "") -> dict:
    """The tradeoff on show: free-form text-to-SQL runs, but its definitions are whatever the model guessed."""
    reply = llm.chat(RAW_SYSTEM, question, visitor, max_tokens=160)
    if reply is None:
        sql, source = RECORDED_RAW, "recorded example (no model answered)"
    else:
        sql = re.sub(r"^```(?:sql)?|```$", "", reply.text.strip()).strip().rstrip(";")
        source = llm.source_label(reply)
    out = {"sql": sql, "source": source, "columns": [], "rows": [], "error": None, "warnings": []}
    try:
        out["columns"], out["rows"] = warehouse.run_untrusted(sql)
    except (sqlite3.Error, sqlite3.Warning) as e:
        out["error"] = f"blocked or failed: {e}"
    if "amount_usd" in sql and "returned" not in sql and "complete" not in sql:
        out["warnings"].append("counts returned orders as revenue; the governed metric excludes them")
    return out
