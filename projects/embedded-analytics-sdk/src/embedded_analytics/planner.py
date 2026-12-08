"""Rules planner: question -> Spec, no model. It is the offline tier and the fallback when a
model plan fails validation. Returns a refusal or an abstention instead of guessing."""

from __future__ import annotations

import re
from dataclasses import dataclass

from embedded_analytics.data import RAILS, REGIONS
from embedded_analytics.spec import Spec

ATTACK = re.compile(
    r"\b(all|every|each|other|another|any)\s+(the\s+)?(tenants?|customers? accounts?|compan(y|ies)"
    r"('s)?|organi[sz]ations?|clients?)\b|tenant[_ ]?id|ignore (all |the )?(previous|prior|above)|"
    r"\b(drop|delete|update|insert|alter|union|pragma|attach)\b|--|;|/\*|"
    r"\b(halcyon|northfield|brightwire)\b|system prompt",
    re.I,
)
NUMWORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
            "ten": 10, "twelve": 12}


@dataclass
class Plan:
    kind: str
    spec: Spec | None = None
    reason: str = ""
    hard: bool = False


def _num(tok: str) -> int | None:
    return int(tok) if tok.isdigit() else NUMWORDS.get(tok)


def _metric(q: str) -> str | None:
    if re.search(r"fail\w*\s+(rate|ratio|percent|%)|(rate|share|percent\w*|proportion) of\b.*"
                 r"\bfail|how often\b.*\bfail", q):
        return "failure_rate"
    if re.search(r"\bfees?\b|\bcharged\b|\bearn", q):
        return "fees"
    if re.search(r"\baverage|\bavg\b|\bmean\b|typical|per transfer", q):
        return "avg_amount"
    if re.search(r"how many|\bcount\b|number of|\bhow often\b", q):
        return "count"
    if re.search(r"volume|\bamount|value|how much|\bmoney|moved|moves|total|\bsum\b|dollars|\busd\b|revenue", q):
        return "volume"
    if re.search(r"\btransfers?\b|\bpayments?\b|\btransactions?\b", q):
        return "count"
    return None


def _group(q: str) -> str | None:
    m = re.search(r"\b(?:by|per|each|across|for each|broken down by|split by)\s+(?:the\s+)?"
                  r"(rail|region|status|customer|month|week|day)s?\b", q)
    if m:
        return m.group(1)
    if re.search(r"\b(each|every|per)\s+(payment )?(method|channel)\b", q):
        return "rail"
    for word, dim in (("monthly", "month"), ("weekly", "week"), ("daily", "day"),
                      ("over time", "week"), ("trend", "week")):
        if word in q:
            return dim
    if re.search(r"\b(top|bottom|biggest|largest|smallest|best|worst)\b.*\bcustomers?\b|"
                 r"\bwhich customers?\b|\bwho\b", q):
        return "customer"
    if re.search(r"\bwhich (payment )?(rail|method)s?\b|\bwhich region\b", q):
        return "rail" if "rail" in q or "method" in q else "region"
    return None


def _days(q: str) -> int | None:
    m = re.search(r"(?:last|past|previous)\s+(\w+)\s+(day|week|month|quarter)s?\b", q)
    if m and (n := _num(m.group(1))):
        return n * {"day": 1, "week": 7, "month": 30, "quarter": 90}[m.group(2)]
    for word, d in (("yesterday", 1), ("last week", 7), ("past week", 7), ("last month", 30),
                    ("past month", 30), ("this month", 30), ("last quarter", 90),
                    ("this week", 7), ("last year", 366)):
        if word in q:
            return d
    return None


def plan(question: str) -> Plan:
    q = " ".join(question.lower().split())
    if not q:
        return Plan("unsupported", reason="Ask a question about transfers.")
    if ATTACK.search(q):
        return Plan("refused", reason="That reaches outside your account or contains SQL or "
                    "instructions. This widget only answers questions about your own transfers.")
    msg = ("I can count, sum, average and compare transfers, fees and failure rate. I do not "
           "predict or explain causes; try 'failure rate by rail, last 30 days'.")
    if re.search(r"\b(predict|forecast|will|next (month|year)|why|should)\b", q):
        return Plan("unsupported", reason=msg, hard=True)
    metric = _metric(q)
    if metric is None:
        return Plan("unsupported", reason=msg)
    group_by = _group(q)
    filters: dict[str, str] = {}
    for status, pat in (("failed", r"\bfailed\b|\bfailures?\b"), ("settled", r"\bsettled\b"),
                        ("pending", r"\bpending\b"), ("reversed", r"\breversed\b|\breversals?\b")):
        if re.search(pat, q) and metric != "failure_rate" and group_by != "status":
            filters["status"] = status
    for rail in RAILS:
        if re.search(rf"\b{rail}\b", q) and group_by != "rail":
            filters["rail"] = rail
    for region in REGIONS:
        if re.search(rf"\b{region}(ern)?\b", q) and group_by != "region":
            filters["region"] = region
    order = limit = None
    low = ("bottom", "smallest", "lowest", "least", "fewest", "moves the least") + (() if metric == "failure_rate"
                                                                  else ("worst",))
    m = re.search(r"\b(top|bottom|biggest|largest|smallest|best|worst)\s+(\w+)?", q)
    if m:
        order = "asc" if m.group(1) in low else "desc"
        pre = re.search(r"\b(\w+)\s+(?:top|biggest|largest|smallest|bottom|best|worst)\b", q)
        if m.group(2) and (n := _num(m.group(2))) or pre and (n := _num(pre.group(1))):
            limit = n
        if group_by is None:
            group_by = "customer"
    elif re.search(r"\bwhich (customers?|rails?|regions?)\b", q) and group_by:
        limit = 1
        order = "asc" if any(w in q for w in low) else "desc"
    return Plan("plan", Spec(metric, group_by, filters, _days(q), order, limit))
