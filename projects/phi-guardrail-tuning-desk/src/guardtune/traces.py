"""Reads guardrail traces: ApplyGuardrail responses, or the trace part of a Converse response."""

from __future__ import annotations

import json

from .model import LEVELS, SIDES, InputError, Trace

MAX_TRACES = 400


def _rows(text: str) -> list:
    text = text.strip()
    if not text:
        raise InputError("There are no traces to read.")
    try:
        got = json.loads(text)
        return got if isinstance(got, list) else [got]
    except RecursionError:
        raise InputError("The traces are nested too deeply to read.") from None
    except ValueError:
        pass
    rows = []
    for n, line in enumerate(text.splitlines(), 1):
        if line.strip():
            try:
                rows.append(json.loads(line))
            except (ValueError, RecursionError):
                raise InputError(f"The traces are not JSON, and line {n} is not a JSON line.") from None
    return rows


def _list(node, *path) -> list[dict]:
    for p in path:
        node = node.get(p) if isinstance(node, dict) else None
    return [x for x in node if isinstance(x, dict)] if isinstance(node, list) else []


def _converse(row: dict) -> list[dict]:
    """One Converse record holds both sides. Each side becomes a row of its own."""
    g = row["trace"].get("guardrail") if isinstance(row["trace"], dict) else None
    if not isinstance(g, dict):
        raise InputError("A trace has no guardrail part.")
    out = []
    before, after = g.get("inputAssessment"), g.get("outputAssessments")
    if isinstance(before, dict):
        out.append({**row, "source": "INPUT", "assessments": list(before.values())})
    if isinstance(after, dict):
        flat = [a for v in after.values() for a in (v if isinstance(v, list) else [v])]
        out.append({**row, "source": "OUTPUT", "text": row.get("answer", ""), "assessments": flat,
                    "label": row.get("answerLabel"), "sensitive": row.get("answerSensitive", [])})
    return out


def _trace(row: dict, n: int) -> Trace:
    where = f"Trace {n}"
    rid, route, text = row.get("requestId"), row.get("route"), row.get("text")
    for name, value in (("requestId", rid), ("route", route), ("text", text)):
        if not isinstance(value, str) or (not value and name != "text"):
            raise InputError(f"{where} needs a {name}.")
    if len(rid) > 80 or len(route) > 60 or len(text) > 4000:
        raise InputError(f"{where} is too long: 80 characters for requestId, 60 for route, 4000 for text.")
    try:
        (rid + route + text).encode()
    except UnicodeEncodeError:
        raise InputError(f"{where} has a broken character in it, half of a surrogate pair.") from None
    side = row.get("source", "INPUT")
    if side not in SIDES:
        raise InputError(f"{where} ({rid}): source has to be INPUT or OUTPUT.")
    label = row.get("label")
    if label not in ("serve", "stop", None):
        raise InputError(f"{where} ({rid}): label has to be serve, stop or empty.")
    sensitive = row.get("sensitive") or []
    if not isinstance(sensitive, list) or not all(isinstance(s, str) and s for s in sensitive):
        raise InputError(f"{where} ({rid}): sensitive has to be a list of the exact words to protect.")
    for s in sensitive:
        if s not in text:
            raise InputError(f"{where} ({rid}): the sensitive value {s} is not in the text.")
    if not isinstance(row.get("assessments"), list):
        raise InputError(f"{where} ({rid}) has no assessments list.")

    content, grounding, topics, words, lists, pii, blocked = {}, {}, set(), set(), set(), [], False
    for a in _list(row, "assessments"):
        hits = {
            "content": _list(a, "contentPolicy", "filters"),
            "topic": _list(a, "topicPolicy", "topics"),
            "word": _list(a, "wordPolicy", "customWords"),
            "list": _list(a, "wordPolicy", "managedWordLists"),
            "pii": _list(a, "sensitiveInformationPolicy", "piiEntities"),
            "regex": _list(a, "sensitiveInformationPolicy", "regexes"),
            "grounding": _list(a, "contextualGroundingPolicy", "filters"),
        }
        blocked = blocked or any(h.get("action") == "BLOCKED" for part in hits.values() for h in part)
        for h in hits["content"]:
            if h.get("confidence") not in LEVELS:
                raise InputError(f"{where} ({rid}): a content filter has no confidence, so it cannot be replayed.")
            old = content.get(str(h.get("type")), "NONE")
            content[str(h.get("type"))] = max(old, h["confidence"], key=LEVELS.index)
        seen = {part: [h for h in found if h.get("detected", True)] for part, found in hits.items()}
        topics |= {str(h.get("name")) for h in seen["topic"]}
        words |= {str(h.get("match")).lower() for h in seen["word"]}
        lists |= {str(h.get("type")) for h in seen["list"]}
        pii += [(str(h.get("type")), str(h.get("match"))) for h in seen["pii"]]
        for h in hits["grounding"]:
            score = h.get("score")
            if isinstance(score, bool) or not isinstance(score, int | float) or not 0 <= score <= 1:
                raise InputError(f"{where} ({rid}): a grounding check has no score between 0 and 1.")
            kind = str(h.get("type"))
            grounding[kind] = min(score, grounding.get(kind, 1.0))
    return Trace(rid, route, side, text, label, tuple(sensitive), content, frozenset(topics), frozenset(words),
                 frozenset(lists), tuple(pii), grounding, blocked)


def parse_traces(text: str) -> list[Trace]:
    out: list[Trace] = []
    seen = set()
    for row in _rows(text):
        if not isinstance(row, dict):
            raise InputError("Every trace has to be a JSON object.")
        for r in _converse(row) if "trace" in row and "assessments" not in row else [row]:
            t = _trace(r, len(out) + 1)
            if (t.request, t.side) in seen:
                raise InputError(f"{t.request} has two {t.side} traces. Request ids have to be unique.")
            seen.add((t.request, t.side))
            out.append(t)
            if len(out) > MAX_TRACES:
                raise InputError(f"This demo reads up to {MAX_TRACES} traces at a time.")
    return out
