"""Rules propose, the model may add, code decides: every item must point at a transcript line that supports it."""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass

from . import llm
from .transcript import Line


@dataclass
class Item:
    kind: str
    text: str
    line: int
    owner: str | None = None
    due: str | None = None
    found_by: str = "rules"

    def as_dict(self) -> dict:
        return asdict(self)


DECIDED = re.compile(r"\b(?:we(?:'ve| have)? (?:decided|agreed)|(?:so )?(?:that's|that is) decided|decided[:,]|decision:|agreed[:,.]|let's go with|we(?:'ll| will| are|'re) go(?:ing)? with|"
                     r"the call is|final answer(?: is|:)|we(?:'re| are) not (?:going to|doing|shipping)|we will not|approved[:,.])", re.I)
UNSETTLED = re.compile(r"\?\s*$|\b(?:should we|could we|can we|maybe|might|not sure|haven't (?:decided|agreed)|not (?:yet )?decided|undecided|still open|i think we should|i'd argue|what if|if we)\b", re.I)
SELF = re.compile(r"\b(?:I'll|I will|I'm going to|I am going to|I can take|let me take|I'm on it to)\b\s+(?P<task>[^.?!;]+)", re.I)
NOT_TASK = re.compile(r"^(?:be honest|be (?:blunt|frank)|say|admit|think about|never|not\b|bet\b|miss\b|have to see)", re.I)
HEDGE = re.compile(r"\b(?:maybe|might|i guess|if i get|no promises)\b", re.I)
ASK = re.compile(r"^(?P<who>(?:Speaker [A-Z]|Person \d+|[A-Z][a-z]+)),\s+(?:can|could|will|would) you\s+(?P<task>[^.?!;]+)", re.I)
THIRD = re.compile(r"\b(?P<who>Speaker [A-Z]|Person \d+|[A-Z][a-z]+) (?:will|is going to|owns|takes)\s+(?P<task>[^.?!;]+)")
LABELLED = re.compile(r"^(?:action(?: item)?|todo):\s*(?P<task>.+)$", re.I)
DUE = re.compile(r"\b(?:by |before |on )?(?:tomorrow|tonight|today|end of (?:day|week|month)|EOD|next (?:week|sprint|Monday|Tuesday|Wednesday|Thursday|Friday)|"
                 r"Monday|Tuesday|Wednesday|Thursday|Friday|(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2})\b", re.I)
NOT_PEOPLE = {"it", "that", "this", "we", "he", "she", "they", "which", "what", "who", "nobody", "everyone", "someone", "battery", "sync", "app", "device"}


def _due(text: str) -> str | None:
    m = DUE.search(text)
    return re.sub(r"^(?:by|before|on) ", "", m[0], flags=re.I) if m else None


def _task(text: str) -> str:
    text = DUE.sub("", text).strip(" ,.:-")
    return text[:1].upper() + text[1:]


def people(lines: list[Line]) -> set[str]:
    names: set[str] = set()
    for x in lines:
        if x.speaker:
            names |= {x.speaker, x.speaker.split()[0]} if not x.speaker.startswith(("Speaker ", "Person ")) else {x.speaker}
    return names


def _full(name: str, lines: list[Line]) -> str:
    matches = {x.speaker for x in lines if x.speaker == name or x.speaker.startswith(name + " ")}
    return matches.pop() if len(matches) == 1 else name


def rules(lines: list[Line]) -> list[Item]:
    out: list[Item] = []
    known = people(lines)
    for x in lines:
        if DECIDED.search(x.text) and not UNSETTLED.search(x.text):
            out.append(Item("decision", x.text, x.n))
        owner = task = None
        if m := LABELLED.match(x.text):
            task, owner = m["task"], x.speaker or None
        elif m := ASK.match(x.text):
            owner, task = _full(m["who"], lines), m["task"]
        elif (m := SELF.search(x.text)) and not NOT_TASK.match(m["task"]) and not HEDGE.search(x.text):
            owner, task = x.speaker or None, m["task"]
        elif (m := THIRD.search(x.text)) and m["who"].lower() not in NOT_PEOPLE and m["who"] in known and not UNSETTLED.search(x.text):
            owner, task = _full(m["who"], lines), m["task"]
        if task:
            out.append(Item("action", _task(task), x.n, owner, _due(x.text)))
    return out


def open_questions(lines: list[Line], items: list[Item]) -> list[dict]:
    used = {i.line for i in items}
    return [{"line": x.n, "text": x.text} for x in lines if x.n not in used and UNSETTLED.search(x.text) and re.search(r"\bwe\b", x.text, re.I)]


SYSTEM = ('Extract from a meeting transcript. Reply with JSON only: {"decisions":[{"line":1,"text":"..."}],"action_items":[{"line":2,"owner":"...","task":"...","due":null}]}. '
          "line is the transcript line number that proves the item. A suggestion or question is not a decision. If there are none, use empty lists.")
STOP = set("the a an and or to of in on for we i will it is be that this with by at our you are they was have has do can".split())


def _words(s: str) -> set[str]:
    return {w[:5] for w in re.findall(r"[a-z0-9']+", s.lower()) if w not in STOP and len(w) > 2}


def validate(raw: dict, lines: list[Line]) -> tuple[list[Item], list[dict]]:
    """Reject anything the cited line does not support."""
    kept: list[Item] = []
    rejected: list[dict] = []
    by_n = {x.n: x for x in lines}
    known = people(lines)
    for kind, key, field in (("decision", "decisions", "text"), ("action", "action_items", "task")):
        rows = raw.get(key)
        for row in (rows if isinstance(rows, list) else [])[:30]:
            if not isinstance(row, dict):
                continue
            text, n = str(row.get(field) or "").strip()[:240], row.get("line")
            line = by_n.get(n) if isinstance(n, int) else None
            claim = _words(text)
            why = None
            if line is None:
                why = "cites a line that does not exist"
            elif not claim or len(claim & _words(line.text)) / len(claim) < 0.5:
                why = "wording is not supported by the cited line"
            elif kind == "decision" and UNSETTLED.search(line.text):
                why = "the cited line is a question or a suggestion, not a decision"
            if why:
                rejected.append({"kind": kind, "text": text, "line": n, "reason": why})
                continue
            owner = str(row.get("owner") or "") or None
            if owner not in known:
                owner = line.speaker or None
            kept.append(Item(kind, text, line.n, owner if kind == "action" else None, _due(line.text) if kind == "action" else None, "model"))
    return kept, rejected


def _parse_json(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        d = json.loads(m[0])
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def run(lines: list[Line], use_model: bool = True, visitor: str = "") -> dict:
    items = rules(lines)
    rejected: list[dict] = []
    model_saw = None
    source = "offline rules (model switched off)"
    if use_model:
        prompt = "\n".join(f"{x.n}. {x.speaker + ': ' if x.speaker else ''}{x.text}" for x in lines[:60])
        try:
            reply = llm.chat(SYSTEM, prompt, visitor=visitor, max_tokens=500)
        except llm.LimitReached:
            reply, source = None, "offline rules (free model limit reached)"
        else:
            source = llm.source_label(reply)
        if reply is not None:
            model_saw = prompt
            raw = _parse_json(reply.text)
            if raw is None:
                source = "offline rules (model reply was not valid JSON)"
            else:
                extra, rejected = validate(raw, lines)
                for e in extra:
                    same = next((i for i in items if i.kind == e.kind and i.line == e.line), None)
                    if same:
                        same.found_by = "rules + model"
                    else:
                        items.append(e)
    items.sort(key=lambda i: (i.line, i.kind))
    return {"items": items, "rejected": rejected, "source": source, "model_saw": model_saw, "open_questions": open_questions(lines, items)}
