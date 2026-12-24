"""The reasoning layer: decide whether it can answer, plan the tool calls, build the context, check the numbers."""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass

from . import llm, metrics
from .data import CLIENTS, q


@dataclass(frozen=True)
class Version:
    name: str
    note: str
    synonyms: bool
    refusals: bool
    decompose: bool
    refuse_stale: bool = False


VERSIONS = {
    "v1": Version("v1", "Keyword match. Always answers with something.", False, False, False),
    "v2": Version("v2", "Adds banker phrasing, step-by-step plans and refusals.", True, True, True),
    "v3": Version("v3", "v2, but refuses anything on books older than 30 days.", True, True, True, True),
}

BASIC = {"revenue": "revenue|sales", "spend:payroll": "payroll", "spend:rent": r"\brent\b", "cash": "cash|balance",
         "overdue": "overdue|past due", "spend": "spend|expenses", "dso": "dso", "concentration": "concentration"}
PHRASES = {
    "revenue": r"invoice\b|invoiced|turnover|top line|bill(ed)? out|how much did they sell",
    "spend:payroll": "wages|salaries|paid (their )?staff",
    "spend:suppliers": "supplier|vendor",
    "spend:debt": "loan payment|debt service|repay",
    "spend": "paid out|outgoings|money out",
    "cash": "money in the bank|liquidity",
    "overdue": "owes? them|late pay|is late|are late|unpaid|collections problem",
    "dso": "days to (get )?pa(id|y)|how long .*(pay|paid)|paying (them )?slow|slow(er)? to pay",
    "concentration": r"concentrat|biggest customer|largest customer|rely|relian|depend",
}
UNKNOWN = [
    (r"\bwill\b|going to|forecast|predict|next (month|quarter|year)", "The books record what happened. They do not say what will happen."),
    (r"credit score|\bfico\b|\bratings?\b", "No credit bureau data is connected."),
    (r"collateral|property|building|equipment worth|valuation|worth\b", "No asset valuations are in the connected books."),
    (r"owner|personal|founder|director", "Only the business's books are connected, not personal finances."),
    (r"ebitda|profit|margin|net income|leverage|\bratios?\b|coverage|covenant",
     "That figure has no approved definition here, so it is not calculated."),
    (r"other bank|competitor|rate are they|interest rate", "Nothing about other lenders' terms is in the books."),
    (r"headcount|how many (people|employees)", "Payroll totals are recorded, headcount is not."),
    (r"why did (they|the client) (hire|choose|decide)", "The books show amounts, not reasons."),
]
MULTI = [
    (r"credit line|lend|borrow|afford|bigger line|increase (the|their) line|healthy|how are they doing|prepare .*(meeting|call)",
     ["cash", "revenue", "overdue", "concentration", "spend:debt"]),
    (r"why (did|is|has) cash|cash (drop|change|fall|fell|move)|what changed",
     ["cash@prior", "cash", "spend:suppliers@prior", "spend:suppliers", "spend:payroll@prior", "spend:payroll", "overdue"]),
]

SYSTEM = ("You plan tool calls for a bank relationship manager's assistant. Allowed metrics:\n"
          + "\n".join(f"- {k}: {d}" for k, d in metrics.DEFINITIONS)
          + '\nReply with JSON only: {"metrics": ["..."]}. If the question cannot be answered from these metrics, reply {"metrics": []}.')


def tokens(text: str) -> int:
    return max(1, round(len(text) / 4))


def find_client(question: str, selected: str) -> tuple[str, str]:
    low = question.lower()
    for cid, name, *_ in CLIENTS:
        if cid in low or name.lower() in low:
            return cid, name
    return selected, next(n for c, n, *_ in CLIENTS if c == selected)


def plan(question: str, client: str, v: Version) -> dict:
    low = question.lower()
    stale_days = (metrics.date(2026, 11, 30) - metrics.synced(client)).days
    if v.refusals:
        for pattern, why in UNKNOWN:
            if re.search(pattern, low):
                return {"metrics": [], "why": why, "open": False}
        if v.refuse_stale and stale_days > 30:
            return {"metrics": [], "why": f"Books are {stale_days} days old.", "open": False}
    if v.decompose:
        for pattern, wanted in MULTI:
            if re.search(pattern, low):
                return {"metrics": wanted, "why": "", "open": False}
    found = [k for k, pattern in BASIC.items() if re.search(pattern, low)]
    if v.synonyms:
        found += [k for k, pattern in PHRASES.items() if k not in found and re.search(pattern, low)]
    if any(k.startswith("spend:") for k in found) and "spend" in found:
        found.remove("spend")
    if not found:
        if v.refusals:
            return {"metrics": [], "why": "No approved metric matches this question.", "open": True}
        found = ["cash"]
    if re.search(r"month before|prior month|previous month", low):
        found = [f"{k}@prior" for k in found]
    return {"metrics": found, "why": "", "open": False}


def model_plan(question: str, visitor: str) -> tuple[list[str] | None, dict | None]:
    reply = llm.chat(SYSTEM, question, visitor, max_tokens=80)
    if not reply:
        return None, None
    found = re.search(r"\{.*\}", reply["text"], re.S)
    try:
        wanted = json.loads(found.group(0))["metrics"]
        allowed = {k for k, _ in metrics.DEFINITIONS}
        return [k for k in wanted if k in allowed], reply
    except (AttributeError, ValueError, KeyError, TypeError):
        return None, reply


def unsupported_numbers(text: str, allowed: str) -> list[str]:
    def numbers(s: str) -> list[str]:
        return [n.replace(",", "").rstrip(".") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", s)]

    known = set(numbers(allowed))
    return [n for n in numbers(text) if n not in known]


def figure_for(key: str, client: str) -> metrics.Figure:
    name, _, when = key.partition("@")
    return metrics.compute(name, client, when or "last")


def answer(question: str, client: str, version: str = "v2", live: bool = False, visitor: str = "") -> dict:
    v = VERSIONS[version]
    t0 = time.perf_counter()
    client, name = find_client(question, client)
    trace: list[dict] = []

    def step(what: str, detail: str) -> None:
        trace.append({"step": what, "detail": detail, "ms": round((time.perf_counter() - t0) * 1000, 1)})

    decided = plan(question, client, v)
    planner, label, rejected = "rules", "", ""
    if live and (decided["metrics"] or decided["open"]):
        wanted, reply = model_plan(question, visitor)
        if not reply:
            step("model plan", "no model answered; rules only")
        elif not wanted:
            step("model plan", f"{reply['model']} proposed no approved metric")
        elif decided["open"]:
            decided, planner = {"metrics": wanted, "why": "", "open": False}, "model"
            step("model plan", f"rules matched nothing; using {reply['model']}: {', '.join(wanted)}")
        else:
            step("model plan", f"{reply['model']} proposed {', '.join(wanted)}; the rules' plan is used")
    step("plan", ", ".join(decided["metrics"]) or "no tool call: " + decided["why"])

    figures = [figure_for(k, client) for k in decided["metrics"]]
    for key, f in zip(decided["metrics"], figures, strict=True):
        step(f"tool {key.partition('@')[0]}", f"{f.label}: {f.shown()} from {len(f.rows)} rows")

    synced = metrics.synced(client).isoformat()
    warnings = []
    if synced < "2026-11-01":
        warnings.append(f"Books last synced {synced}. Anything after that date is unknown.")
    if figures:
        status, text = "answered", " ".join(f"{f.label}: {f.shown()} [{i}]." for i, f in enumerate(figures, 1))
        if "credit" in question.lower() or "lend" in question.lower():
            text += " These are the facts for the decision. The assistant does not make it."
    else:
        status, text = "unknown", f"I don't know. {decided['why']}"

    context = (f"Client: {name}. Books synced {synced}.\n"
               + "\n".join(f"[{i}] {f.label} = {f.shown()} ({f.definition})" for i, f in enumerate(figures, 1))
               + f"\nQuestion: {question}")
    summary = ""
    if live and figures:
        reply = llm.chat("You brief a bank relationship manager. In at most two short sentences, say what matters. Use only figures "
                         "in the context, copied exactly. Do not calculate new numbers.", context, visitor, max_tokens=90)
        if reply:
            extra = unsupported_numbers(reply["text"], context)
            label = reply["label"] or reply["model"]
            if extra:
                rejected = f"Model wording rejected: it stated {', '.join(extra)}, which is in no source."
                step("number check", rejected)
            else:
                summary = reply["text"]
                step("number check", "every number in the model's wording appears in the context")
        else:
            step("model wording", "no model answered; showing the figures only")

    return {"question": question, "client": client, "client_name": name, "version": version, "status": status, "answer": text,
            "summary": summary, "model_label": label, "rejected": rejected, "planner": planner, "warnings": warnings,
            "figures": [f.public() for f in figures], "plan": decided["metrics"], "context": context,
            "context_tokens": tokens(SYSTEM) + tokens(context), "trace": trace}


def retraces(figure: metrics.Figure) -> bool:
    """Re-derive a figure from the source tables for its cited rows, without the SQL that produced it."""
    if not figure.rows:
        return figure.value == 0
    ids = [r["id"] for r in figure.rows]
    marks = ",".join("?" * len(ids))
    invoices = q(f"SELECT * FROM invoice WHERE id IN ({marks})", *ids)
    payments = q(f"SELECT id, client, cents FROM payment WHERE id IN ({marks})", *ids)
    if len(invoices) + len(payments) != len(ids):
        return False
    if figure.unit == "usd":
        sign = -1 if figure.key == "cash" else 1
        return figure.opening + sum(r["cents"] for r in invoices) + sign * sum(r["cents"] for r in payments) == figure.value
    total = sum(r["cents"] for r in invoices)
    if figure.unit == "days":
        days = sum((metrics.date.fromisoformat(r["paid"]) - metrics.date.fromisoformat(r["issued"])).days * r["cents"] for r in invoices)
        return abs(days / total - figure.value) < 1e-6
    start, end = metrics.months_back(invoices[0]["client"], 3)
    all_sales = q("SELECT SUM(cents) AS c FROM invoice WHERE client=? AND issued BETWEEN ? AND ?", invoices[0]["client"], start, end)
    return abs(100 * total / all_sales[0]["c"] - figure.value) < 1e-6
