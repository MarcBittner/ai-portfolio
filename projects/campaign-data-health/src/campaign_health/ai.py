"""The model writes and translates; code checks what it wrote."""

from __future__ import annotations

import json
import re

from . import llm
from .checks import METRICS, series
from .data import CLIENTS, SOURCES, TODAY

_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _numbers(text: str) -> set[float]:
    return {float(n.replace(",", "")) for n in _NUM.findall(text)}


_CLIENT_FACTS = {
    "fault": ("Today's report is delayed", "One of our data feeds has an error on our side",
              "We will send the report once it is corrected and re-checked"),
    "real_change": ("Today's numbers moved noticeably", "We have confirmed the change is real",
                    "The report is on its way"),
    "unexplained": ("Part of today's data is still being checked", "An analyst is looking at it",
                    "Yesterday's report stays available meanwhile"),
    "healthy": ("Today's report is ready", "Everything is in its usual range",
                "No action is needed"),
}


def facts_for(result: dict, client: str, audience: str) -> list[str]:
    if audience == "client":
        lines = [f"Client: {CLIENTS[client]}", *_CLIENT_FACTS[result["verdict"]]]
    else:
        lines = [f"Client: {CLIENTS[client]}", f"Verdict: {result['headline']}",
                 f"Cause: {result['cause']}", f"Next step: {result['action']}"]
    for a in result["anomalies"]:
        # a client note must never quote a figure we are about to say is wrong
        if a["flagged"] and not (audience == "client" and result["verdict"] != "real_change"):
            lines.append(f"{a['label']}: {a['actual']} today, usually about {a['expected']}")
    if audience == "engineer":
        lines += [f"Failed test {t['id']}: {t['value']} {t['unit']}"
                  for t in result["tests"] if not t["passed"]]
    return lines


def template_note(result: dict, client: str, audience: str) -> str:
    if audience == "engineer":
        return " ".join(f"{line.rstrip('.')}." for line in facts_for(result, client, audience))
    body = " ".join(f"{line}." for line in facts_for(result, client, audience)[1:])
    return f"Hi {CLIENTS[client]} team. {body}"


def check_note(text: str, facts: list[str], audience: str, result: dict) -> str | None:
    """Return the reason to reject a model draft, or None."""
    if not text.strip():
        return "empty draft"
    if not text.rstrip().endswith((".", "!", "?", '"')):
        return "it was cut off mid-sentence"
    if "attach" in text.lower():
        return "it mentions an attachment, and there is none"
    unknown = _numbers(text) - _numbers("\n".join(facts))
    if unknown:
        return f"it states a number that is not in the evidence: {sorted(unknown)[0]:g}"
    if audience == "client" and result["verdict"] in ("fault", "unexplained"):
        low = text.lower()
        if any(w in low for w in ("record high", "great news", "grew", "growth", "increase in")):
            return "it presents unverified data as performance news"
    return None


def draft_note(result: dict, client: str, audience: str, visitor: str = "") -> dict:
    facts = facts_for(result, client, audience)
    who = ("a short, calm note to the client, plain words, no jargon" if audience == "client"
           else "a short incident note for the on-call data engineer")
    system = (f"Write {who}. At most 2 short sentences. Use only the facts given. "
              "Copy numbers exactly or leave them out.")
    fallback = {"text": template_note(result, client, audience), "by": "template"}
    try:
        reply = llm.chat(system, "\n".join(facts), visitor=visitor, max_tokens=90)
    except llm.GatewayUnavailable:
        return fallback | {"label": "No model answered; this is the built-in template."}
    problem = check_note(reply["text"], facts, audience, result)
    if problem:
        return fallback | {"label": f"Model draft rejected because {problem}. Template shown.",
                           "rejected": reply["text"]}
    label = (f"Written by {reply['model'] or 'the gateway model'} ({reply['tier']} tier); "
             "numbers checked against the evidence.")
    if reply["tier"] == "fallback":
        label += " This is a small backup model, so expect plainer writing."
    return {"text": reply["text"].strip(), "by": reply["tier"], "label": label}


def keyword_query(question: str) -> dict:
    q = question.lower()
    metric = next((m for words, m in (
        (("spend", "cost", "budget"), "spend"), (("click",), "clicks"),
        (("session", "traffic", "visit"), "sessions"), (("revenue", "sales"), "revenue"),
    ) if any(w in q for w in words)), None)
    source = next((s for s in ("social", "search") if s in q), None)
    days = re.search(r"(\d+)\s*days?", q)
    return {"metric": metric, "source": f"{source}_ads" if source else None,
            "days": int(days.group(1)) if days else (1 if "today" in q else 7)}


def validate_query(spec: object) -> dict | None:
    if not isinstance(spec, dict) or spec.get("metric") not in METRICS:
        return None
    source = spec.get("source") or None
    if source is not None and source not in SOURCES:
        return None
    days = spec.get("days")
    if not isinstance(days, int) or not 1 <= days <= TODAY + 1:
        return None
    return {"metric": spec["metric"], "source": source, "days": days}


def ask(db, client: str, question: str, held: list[str], visitor: str = "") -> dict:
    system = ('Turn the question into JSON only: {"metric": "spend|clicks|sessions|revenue", '
              '"source": "search_ads|social_ads|null", "days": 1-56}. today=1, last week=7.')
    by, label, spec = "keywords", "No model answered; matched by keywords.", None
    try:
        reply = llm.chat(system, question, visitor=visitor, max_tokens=60)
        found = re.search(r"\{.*?\}", reply["text"], re.S)
        raw = json.loads(found.group(0)) if found else None
        if isinstance(raw, dict) and raw.get("source") == "null":
            raw["source"] = None
        spec = validate_query(raw)
        if spec:
            by = reply["tier"]
            label = f"Query written by {reply['model']} ({reply['tier']} tier), validated by code."
        else:
            label = "The model's query failed validation; matched by keywords."
    except (llm.GatewayUnavailable, ValueError):
        pass
    spec = spec or validate_query(keyword_query(question))
    if not spec:
        return {"refused": "I can answer about ad spend, ad clicks, sessions or revenue for"
                           f" {CLIENTS[client]} only.", "by": by, "label": label}
    values = series(db, spec["metric"], spec["source"])[-spec["days"]:]
    tainted = [s for s in held
               if spec["source"] in (None, s) and any(series(db, spec["metric"], s))]
    return {"query": spec, "value": round(sum(values)), "by": by, "label": label,
            "warning": f"Includes today's data from {', '.join(tainted)}, which failed its tests."
            if tainted else None}
