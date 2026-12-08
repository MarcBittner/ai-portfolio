"""Deterministic minutes extraction plus the guard for the model's summary.

Code finds decisions and action items and owns owners and due dates; the model only
phrases a short summary, and that summary is kept only if it passes `check_summary`."""

from __future__ import annotations

import calendar
import re
from datetime import date, timedelta

from board_gov import llm

VERBS = (r"send|draft|prepare|circulate|book|file|confirm|share|review|follow up|update|"
         r"schedule|collect|present|contact|bring|finish|write|check|arrange|report|"
         r"look into|make sure|chase|look at")
MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}
WEEKDAYS = {d.lower(): i for i, d in enumerate(calendar.day_name)}
NOT_NAMES = {"The", "We", "It", "This", "That", "They", "There", "I", "He", "She", "You"}

FIRST_PERSON = re.compile(rf"\bI(?: will|'ll) (?:{VERBS})\b", re.I)
NAMED = re.compile(rf"\b([A-Z][a-z]+) (?:will|to) (?:{VERBS})\b")
DIRECTED = re.compile(r"^([A-Z][a-z]+), (?:can you|could you|please) \w+")
DECISION = re.compile(r"\bmotion carried\b|\bresolved:|\bagreed\b|\bapproved\b", re.I)
DUE_DATE = re.compile(rf"\bby (\d{{1,2}}) ({'|'.join(m.title() for m in MONTHS)})\b")
DUE_WEEKDAY = re.compile(rf"\bby ({'|'.join(d.title() for d in WEEKDAYS)})\b")
DUE_EOM = re.compile(r"\bby (?:the )?end of (?:the )?month\b", re.I)
DUE_NEXT = re.compile(r"\bbefore the next meeting\b", re.I)


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def parse_due(sentence: str, meeting_date: str) -> tuple[str | None, str | None]:
    base = date.fromisoformat(meeting_date)
    if m := DUE_DATE.search(sentence):
        d = date(base.year, MONTHS[m.group(2).lower()], int(m.group(1)))
        if d < base:
            d = d.replace(year=base.year + 1)
        return d.isoformat(), m.group(0)
    if m := DUE_WEEKDAY.search(sentence):
        ahead = (WEEKDAYS[m.group(1).lower()] - base.weekday()) % 7 or 7
        return (base + timedelta(days=ahead)).isoformat(), m.group(0)
    if m := DUE_EOM.search(sentence):
        last = calendar.monthrange(base.year, base.month)[1]
        return date(base.year, base.month, last).isoformat(), m.group(0)
    if m := DUE_NEXT.search(sentence):
        return None, m.group(0)
    return None, None


def _owner(first: str, members: list[dict]) -> dict | None:
    hits = [m for m in members if m["name"].split()[0].lower() == first.lower()]
    return hits[0] if len(hits) == 1 else None


def extract(lines: list[dict], members: list[dict], meeting_date: str) -> dict:
    """lines: [{n, speaker, text}]; members: assignable people of the meeting's organisation."""
    items, decisions = [], []
    for ln in lines:
        text = ln["text"]
        if DECISION.search(text):
            decisions.append({"line": ln["n"], "text": text.strip()})
        for sent in sentences(text):
            who_first = None
            if FIRST_PERSON.search(sent):
                who_first = ln["speaker"].split()[0]
            elif m := DIRECTED.match(sent):
                who_first = m.group(1)
            elif m := NAMED.search(sent):
                who_first = m.group(1)
                if who_first in NOT_NAMES:
                    continue
            else:
                continue
            owner = _owner(who_first, members)
            due, due_text = parse_due(sent, meeting_date)
            flag = None if owner else f"{who_first} is not a board member, so no owner can be set"
            items.append({"line": ln["n"], "text": sent.rstrip("?"),
                          "owner_id": owner["id"] if owner else None,
                          "owner_label": owner["name"] if owner else who_first,
                          "due": due, "due_text": due_text, "flag": flag})
    return {"items": items, "decisions": decisions}


def deterministic_summary(result: dict) -> str:
    d, i = result["decisions"], result["items"]
    parts = [f"{len(d)} decision{'s' if len(d) != 1 else ''} and "
             f"{len(i)} action item{'s' if len(i) != 1 else ''} found."]
    if d:
        parts.append("Decisions: " + "; ".join(f"line {x['line']}" for x in d) + ".")
    if i:
        parts.append("Actions: " + "; ".join(
            f"{x['owner_label']} (line {x['line']})" for x in i) + ".")
    return " ".join(parts)


CITE = re.compile(r"\[L(\d+)\]")
NUM = re.compile(r"\d[\d,]*\.?\d*")


def check_summary(summary: str, lines: list[dict]) -> str | None:
    """None if the summary is acceptable, else the reason it was rejected."""
    summary = summary.strip()
    if not summary or len(summary) > 700:
        return "empty or too long"
    cited = [int(c) for c in CITE.findall(summary)]
    if not cited:
        return "no line citations"
    valid = {ln["n"] for ln in lines}
    if any(c not in valid for c in cited):
        return "cites a line that does not exist"
    corpus = " ".join(ln["text"] for ln in lines).replace(",", "")
    body = CITE.sub("", summary).replace(",", "")
    for num in NUM.findall(body):
        num = num.rstrip(".")
        if num and num not in corpus:
            return f"states a number ({num}) that is not in the transcript"
    return None


SYSTEM = ("Rewrite these board meeting facts as two or three plain sentences. Keep every [L#] "
          "tag exactly as written, placed after the fact it belongs to. Add nothing that is "
          "not in the facts.")


def facts_prompt(result: dict) -> str:
    rows = [f"Decision [L{d['line']}]: {d['text']}" for d in result["decisions"][:4]]
    rows += [f"Action [L{i['line']}]: {i['owner_label']} - {i['text']}"
             + (f" ({i['due_text']})" if i["due_text"] else "") for i in result["items"][:5]]
    return "\n".join(rows)


def analyse(lines: list[dict], members: list[dict], meeting_date: str,
            visitor: str = "") -> dict:
    result = extract(lines, members, meeting_date)
    fallback = deterministic_summary(result)
    out = {**result, "summary": fallback, "summary_source": "deterministic", "tier": None,
           "note": None}
    if not llm.configured():
        out["note"] = "no model gateway configured"
        return out
    try:
        reply = llm.chat(SYSTEM, facts_prompt(result), visitor=visitor, max_tokens=110,
                         timeout=60.0)
    except llm.GatewayUnavailable as exc:
        out["note"] = f"model unavailable ({exc}); deterministic summary shown"
        return out
    reason = check_summary(reply["text"], lines)
    if reason:
        out["note"] = f"model summary rejected: {reason}; deterministic summary shown"
        out["tier"] = reply["tier"]
        return out
    out.update(summary=reply["text"].strip(), summary_source="model", tier=reply["tier"],
               note=reply["label"] or None)
    return out
