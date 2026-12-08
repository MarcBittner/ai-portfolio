"""Stage 4: the narrative line and the model-assisted matter proposal. The model only
phrases or proposes; code validates what comes back."""

from __future__ import annotations

import re

from . import llm
from .data import MATTERS, Event
from .pipeline import tokens

VERBS = {"doc": "Drafted and revised", "email": "Corresponded regarding", "call": "Telephone conference regarding",
         "browser": "Legal research regarding", "calendar": "Attended"}
MAX_WORDS = 30

SYSTEM = ("You write one line for a law-firm time entry. One sentence, past tense, at most 20 words. "
          "Use only facts in the activity list. Do not invent names, dates or numbers.")


def _clean(title: str) -> str:
    t = re.sub(r"^(re|fwd):\s*", "", title, flags=re.I)
    return re.sub(r"\.(docx|xlsx|pdf)$", "", t, flags=re.I)


def template(events: list[Event]) -> str:
    parts: list[str] = []
    for e in events:
        verb, title = VERBS[e.source], _clean(e.title)
        if e.source == "call" and title.lower().startswith("call with "):
            verb, title = "Telephone conference with", title[10:]
        p = f"{verb.lower() if parts else verb} {title}"
        if p not in parts:
            parts.append(p)
    return "; ".join(parts[:3]) + "."


def build_prompt(matter_id: str, events: list[Event]) -> str:
    lines = "\n".join(f"- {e.source}: {_clean(e.title)} ({e.detail})" for e in events[:4])
    return f"Matter: {MATTERS[matter_id]['name']}\nActivity:\n{lines}\nTime entry line:"


def validate(text: str, matter_id: str, events: list[Event]) -> str | None:
    """Return a rejection reason, or None when the line is grounded."""
    line = text.strip().strip('"')
    if not line:
        return "empty"
    if len(line.split()) > MAX_WORDS:
        return "too long"
    bare = re.sub(r"\b(?:v|vs|mr|mrs|ms|dr|inc)\.", "", line, flags=re.I)
    if len(re.findall(r"[.!?](?:\s|$)", bare)) > 1 or "\n" in line:
        return "more than one sentence"
    src = tokens(" ".join(f"{e.title} {e.detail}" for e in events) + " " + MATTERS[matter_id]["name"])
    src |= {w for t in list(src) for w in re.split(r"[\-]", t)}
    for num in re.findall(r"\d+", line):
        if num not in " ".join(src):
            return f"number {num} not in the activity"
    words = re.findall(r"[A-Za-z][A-Za-z\-]*", line)
    for w in words[1:]:
        if w[0].isupper() and w.lower() not in src:
            return f"name '{w}' not in the activity"
    return None


def describe(matter_id: str, events: list[Event], visitor: str = "") -> dict:
    fallback = template(events)
    try:
        text, tier, label = llm.chat(SYSTEM, build_prompt(matter_id, events), visitor, max_tokens=50)
    except llm.RateLimited:
        return {"text": fallback, "source": "template", "tier": "offline",
                "label": "Visit limit reached; showing the rule-based line.", "rejected": None}
    except llm.LLMUnavailable as exc:
        return {"text": fallback, "source": "template", "tier": "offline",
                "label": f"No model reachable ({exc}); showing the rule-based line.", "rejected": None}
    why = validate(text, matter_id, events)
    if why:
        return {"text": fallback, "source": "template", "tier": tier, "label": label,
                "rejected": {"model_said": text, "reason": why}}
    return {"text": text.strip().strip('"'), "source": "model", "tier": tier, "label": label,
            "rejected": None}


PROPOSE_SYSTEM = ("You assign one work event to a legal matter. Reply with exactly one matter id from the "
                  "list, or the word unsure.")


def propose_matter(event: Event, neighbours: list[Event], candidates: list[str], visitor: str = "") -> dict:
    cands = candidates or list(MATTERS)
    menu = "\n".join(f"{m}: {MATTERS[m]['name']}" for m in cands)
    ctx = "\n".join(f"- {n.source}: {_clean(n.title)} ({n.detail})" for n in neighbours)
    prompt = (f"Matters:\n{menu}\nNearby work:\n{ctx or '- none'}\n"
              f"Event: {event.source}: {_clean(event.title)} ({event.detail})\nMatter id:")
    try:
        text, tier, label = llm.chat(PROPOSE_SYSTEM, prompt, visitor, max_tokens=12)
    except llm.LLMUnavailable as exc:
        return {"matter": None, "tier": "offline", "label": f"No model reachable ({exc}).", "answer": None}
    hits = [m for m in cands if m in text]
    if len(hits) == 1:
        return {"matter": hits[0], "tier": tier, "label": label, "answer": text}
    return {"matter": None, "tier": tier, "label": label, "answer": text,
            "note": "No single listed matter in the reply; left for you to decide."}
