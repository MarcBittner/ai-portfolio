"""The two places a language model helps, each with a plain answer when there is none.

A model may write an answer to be graded, and may point at the sentence about a change the reader missed. It never
supplies a time, an owner or a verdict: code reads those from the text itself.
"""
import http.client
import json
import os
import re
import socket
import urllib.request
from urllib.parse import urlsplit

from .model import Scenario
from .reading import Item, Reading, read_quote
from .rules import RULES
from .solver import best_plans
from .writing import brief_text, solution_text

ANSWER = ("You are an IT manager. Answer the brief with a change plan of at most 350 words. "
          "Write one line per change that begins with its id, then the start as a day and 24-hour time such as "
          "Sat 20:00, the end, the owner exactly as named, the backout minutes and the check before release. "
          "Say which changes you defer and why, and who is told.")
FIND = ("You are given a change plan and a list of changes. For each listed change, copy the one passage of the plan "
        "that says when it runs and who does it, or that it is deferred. Copy it character for character. "
        'Reply with JSON only: [{"change": "<id>", "quote": "<passage>"}]. Leave out a change the plan does not cover.')


def gateway(system: str, prompt: str, visitor: str, limit: int = 1400) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": limit}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "user-agent": "change-weekend-answer-check"})
    # An address that swallows packets is found out in seconds, a slow model still gets its time
    at = urlsplit(req.full_url)
    socket.create_connection((at.hostname, at.port or (443 if at.scheme == "https" else 80)), timeout=3).close()
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    text = d["choices"][0]["message"]["content"]
    if not isinstance(text, str) or not text.strip():
        raise RuntimeError("empty reply")
    return text.strip(), str(d.get("x_label") or d.get("x_tier") or d.get("model") or "language model")


def _ask(system: str, prompt: str, visitor: str) -> tuple[str, str] | None:
    if not os.environ.get("LLM_GATEWAY_URL"):
        return None
    try:
        return gateway(system, prompt, visitor)
    except (OSError, http.client.HTTPException, RuntimeError, LookupError, TypeError, ValueError, AttributeError):
        return None


def hasty_plan(sc: Scenario) -> str:
    """A planner that makes one common mistake: it never leaves time to back out."""
    for forget in ({"backout"}, {"backout", "deadline", "backup"}, set(RULES) - {"order"}):
        best = best_plans(sc, frozenset(forget))
        if best.plans:
            return solution_text(sc, best.plans[0], go_no_go=False, why_deferred=False)
    return "No plan found for this brief."


def answer(sc: Scenario, visitor: str = "") -> dict:
    got = _ask(ANSWER, brief_text(sc), visitor)
    if got and any(re.search(rf"\b{re.escape(c.id)}\b", got[0], re.I) for c in sc.changes):
        return {"text": got[0][:12_000], "by_model": True, "source": got[1]}
    why = "The model gave no usable plan" if got else "No model is available"
    return {"text": hasty_plan(sc), "by_model": False,
            "source": f"{why}. A simple rule-based planner wrote this. It forgets backout time on purpose."}


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def quoted_item(sc: Scenario, text: str, change: str, quote: str) -> Item | None:
    """The step in a quoted passage, or None unless the passage is in the answer and holds a time or a deferral."""
    if change not in sc.by_id or len(quote) < 8 or _flat(quote) not in _flat(text):
        return None
    item = read_quote(sc, change, quote)
    if item.start is None and not item.deferred:
        return None
    first = _flat(quote.strip().splitlines()[0])
    item.line = next((n for n, x in enumerate(text.split("\n")) if x.strip() and
                      (first in _flat(x) or _flat(x) in first)), 0)
    item.by_model = True
    return item


def unread(sc: Scenario, r: Reading) -> list[str]:
    return [c.id for c in sc.changes
            if (i := r.get(c.id)) is None or (not i.deferred and (i.start is None or i.owner is None))]


def with_quotes(sc: Scenario, text: str, r: Reading, quotes: list[dict]) -> Reading:
    for q in quotes:
        old = r.get(q["change"])
        item = quoted_item(sc, text, q["change"], q["quote"]) if q["change"] in unread(sc, r) else None
        if item:
            r.items = [i for i in r.items if i is not old] + [item]
    return r


def find_missing(sc: Scenario, text: str, r: Reading, visitor: str = "") -> dict:
    missing = unread(sc, r)
    if not missing:
        return {"quotes": [], "by_model": False, "source": "", "note": "Every change is already read."}
    names = "\n".join(f"{i}: {sc.by_id[i].title}" for i in missing)
    got = _ask(FIND, f"Changes:\n{names}\n\nPlan:\n{text}", visitor)
    if not got:
        return {"quotes": [], "by_model": False, "source": "",
                "note": f"No model is available, so nothing more could be read. "
                        f"Add a line such as: {missing[0]} {sc.windows[0].opens}, {sc.by_id[missing[0]].can_do[0]}"}
    try:
        m = re.search(r"\[.*\]", got[0], re.S)
        rows = json.loads(m[0]) if m else []
        rows = [q for q in rows if isinstance(q, dict) and isinstance(q.get("change"), str)
                and isinstance(q.get("quote"), str)]
    except ValueError:
        rows = []
    kept = [{"change": q["change"], "quote": q["quote"]} for q in rows
            if q["change"] in missing and quoted_item(sc, text, q["change"], q["quote"])]
    refused = len(rows) - len(kept)
    note = f"The model found {len(kept)} of {len(missing)} unread changes."
    if refused:
        note += f" {refused} of its quotes were refused: not in the answer, or without a time."
    return {"quotes": kept, "by_model": True, "source": got[1], "note": note}
