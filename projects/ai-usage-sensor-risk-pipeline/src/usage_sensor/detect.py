"""Stateless stages: sensitive-data findings, redaction and AI-application classification."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from . import llm
from .data import APPS, CATEGORIES

PATTERNS = [
    ("secret", "aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("secret", "private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]{0,400}")),
    ("secret", "bearer_token", re.compile(r"\b[Bb]earer\s+[A-Za-z0-9._-]{20,}")),
    ("pii", "ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("pii", "email", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
    ("pii", "card", re.compile(r"\b(?:\d[ -]?){13,16}\b")),
]


def _luhn(digits: str) -> bool:
    total, flip = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if flip:
            d = d * 2 - 9 if d * 2 > 9 else d * 2
        total += d
        flip = not flip
    return total % 10 == 0


def findings(text: str) -> list[dict]:
    out = []
    for cls, kind, rx in PATTERNS:
        for m in rx.finditer(text or ""):
            if kind == "card" and not _luhn(re.sub(r"\D", "", m.group())):
                continue
            out.append({"class": cls, "kind": kind, "span": [m.start(), m.end()]})
    return out


def redact(text: str, found: list[dict]) -> str:
    for f in sorted(found, key=lambda f: -f["span"][0]):
        a, b = f["span"]
        text = text[:a] + f"[{f['kind'].upper()}]" + text[b:]
    return text


PATH_STRONG = ("/chat/completions", "/completions", "/conversation", "/generate", "/complete",
               "/v1/messages")
SHAPE_KEYS = {"prompt", "messages", "model", "temperature"}
NAME_WORDS = ("ai", "assistant", "copilot", "gpt", "bot", "chat")
CATEGORY_WORDS = [
    ("image-generation", ("image", "draw", "studio", "render")),
    ("code-assistant", ("code", "complete", "pilot", "refactor")),
    ("notes-ai", ("note", "memo", "summar")),
]
AI_AT, AMBIGUOUS_AT = 3, 1


@dataclass
class Classification:
    ai: bool | None
    app: str | None
    category: str | None
    source: str
    evidence: list[str] = field(default_factory=list)
    model_label: str = ""


def _signature(ev: dict) -> str | None:
    host = ev["host"].lower()
    for app_id, a in APPS.items():
        if any(host == h or host.endswith("." + h) for h in a["hosts"]):
            return app_id
        if ev["process"] and ev["process"] in a["processes"]:
            return app_id
    return None


def _signals(ev: dict) -> tuple[int, list[str]]:
    pts, why = 0, []
    if any(ev["path"].endswith(p) for p in PATH_STRONG):
        pts += 2
        why.append(f"path {ev['path']} looks like a completion endpoint")
    keys = SHAPE_KEYS & set(ev["shape"])
    if keys:
        pts += min(2, len(keys))
        why.append("request fields: " + ", ".join(sorted(keys)))
    blob = " ".join([ev["title"], ev["host"]]).lower()
    if any(re.search(rf"\b{w}\b", blob) for w in NAME_WORDS):
        pts += 1
        why.append("page or host names an assistant")
    return pts, why


def _category_guess(ev: dict) -> str:
    blob = " ".join([ev["path"], ev["title"], ev["host"]]).lower()
    for cat, words in CATEGORY_WORDS:
        if any(w in blob for w in words):
            return cat
    return "chat-assistant"


def _ask_model(ev: dict, visitor: str) -> tuple[bool | None, str | None, str]:
    system = ('You label network observations. Reply with JSON only: {"ai": true|false, '
              '"category": one of ' + json.dumps(CATEGORIES) + ' or null}.')
    prompt = (f"host={ev['host']} path={ev['path']} title={ev['title']!r} "
              f"request_fields={ev['shape']}")
    try:
        reply = llm.chat(system, prompt, visitor, max_tokens=40)
    except llm.LimitReached:
        return None, None, "model busy or rate limit reached"
    if reply is None:
        return None, None, ""
    m = re.search(r"\{.*?\}", reply.text, re.S)
    try:
        d = json.loads(m.group()) if m else {}
    except ValueError:
        d = {}
    ai = d.get("ai")
    cat = d.get("category")
    if not isinstance(ai, bool) or (ai and cat not in CATEGORIES):
        return None, None, llm.source_label(reply, used_fallback=True)
    return ai, cat if ai else None, llm.source_label(reply)


def classify(ev: dict, use_llm: bool = False, visitor: str = "") -> Classification:
    app = _signature(ev)
    if app:
        return Classification(True, app, APPS[app]["category"], "signature",
                              [f"matched {APPS[app]['name']} host or process"])
    pts, why = _signals(ev)
    if pts >= AI_AT:
        return Classification(True, None, _category_guess(ev), "heuristic", why)
    if pts < AMBIGUOUS_AT:
        return Classification(False, None, None, "heuristic", ["no AI traffic shape"])
    if use_llm and llm.enabled():
        ai, cat, label = _ask_model(ev, visitor)
        if ai is not None:
            return Classification(ai, None, cat, "model", why, label)
        return Classification(None, None, None, "abstain", why,
                              label or "model unavailable; sent to review")
    return Classification(None, None, None, "abstain", why, "sent to review")
