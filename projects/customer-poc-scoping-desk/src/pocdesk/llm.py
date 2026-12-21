"""Model calls through the shared gateway. The model proposes questions and phrases a summary; code decides everything else.

A proposed question is kept only when its quote is in the notes. A summary is kept only when every number it states is in the facts.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

TIMEOUT = 110

QUESTIONS_SYSTEM = (
    "You review customer discovery notes for a solutions architect. Reply with one JSON object only: "
    '{"questions": [{"question": "one question ending in ?", "quote": "exact words copied from the notes"}]}. '
    "Give at most three follow-up questions about gaps, risks or unstated assumptions. Do not invent numbers or facts."
)
NARRATE_SYSTEM = (
    "You write for a solutions architect. In at most three short sentences say which option the trade study recommends, "
    "how close the call is and what the spikes must settle. Use only the facts given. Do not add numbers that are not in the facts."
)


@dataclass
class Reply:
    text: str
    tier: str
    label: str
    ok: bool


def _call(system: str, prompt: str, visitor: str, max_tokens: int) -> Reply:
    base = os.environ.get("LLM_GATEWAY_URL")
    if not base:
        return Reply("", "offline", "no gateway configured: rule-based result only", False)
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": max_tokens}
    req = urllib.request.Request(base.rstrip("/") + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json", "x-visitor-id": visitor})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
            d = json.loads(resp.read())
        text = d["choices"][0]["message"]["content"].strip()
        tier, label = str(d.get("x_tier", "")), str(d.get("x_label", ""))
    except urllib.error.HTTPError as exc:
        why = "busy or rate limited" if exc.code == 429 else f"error {exc.code}"
        return Reply("", "offline", f"gateway {why}: rule-based result only", False)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Reply("", "offline", "gateway unreachable: rule-based result only", False)
    if tier == "offline" or not text:
        return Reply("", "offline", label or "gateway offline tier: rule-based result only", False)
    return Reply(text, tier, label, True)


def parse_json(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def merge_questions(proposal: dict | None, notes: str, existing: list[str]) -> tuple[list[dict], list[dict]]:
    accepted: list[dict] = []
    rejected: list[dict] = []
    if not isinstance(proposal, dict):
        return accepted, rejected
    seen = {_norm(q) for q in existing}
    for item in (proposal.get("questions") or [])[:5]:
        if not isinstance(item, dict):
            continue
        q, quote = str(item.get("question", "")).strip(), str(item.get("quote", "")).strip()
        if len(quote) < 4 or quote.lower() not in notes.lower():
            rejected.append({"question": q, "why": "quoted evidence is not in the notes"})
        elif not q.endswith("?") or len(q) > 220:
            rejected.append({"question": q, "why": "must be one sentence ending in ? and under 220 characters"})
        elif not _numbers(q) <= _numbers(quote):
            rejected.append({"question": q, "why": "states a number that is not in the quote"})
        elif _norm(q) in seen:
            rejected.append({"question": q, "why": "already asked by the rule-based discovery"})
        elif len(accepted) < 3:
            seen.add(_norm(q))
            accepted.append({"question": q, "quote": quote, "source": "model"})
    return accepted, rejected


def propose_questions(notes: str, existing: list[str], visitor: str = "") -> tuple[list[dict], list[dict], Reply]:
    r = _call(QUESTIONS_SYSTEM, f"Notes:\n{notes}\n\nAlready asked:\n" + "\n".join(f"- {q}" for q in existing), visitor, 180)
    if not r.ok:
        return [], [], r
    d = parse_json(r.text)
    if d is None:
        return [], [], Reply("", r.tier, f"{r.label}: reply was not valid JSON, rule-based questions only", False)
    accepted, rejected = merge_questions(d, notes, existing)
    return accepted, rejected, r


def facts_for(ts: dict, disc: dict) -> dict:
    return {"winner": ts["winner"], "ranking": ts["ranking"], "margin_points": ts["margin"], "close_call": ts["close_call"], "winner_unproven": ts["winner_unproven"],
            "spikes": len(ts["spikes"]), "open_questions": len(disc["open_questions"])}


def template(f: dict) -> str:
    if f["winner"] is None:
        return "Every option was eliminated by a hard constraint; discovery has to reopen before a proof of concept is scoped."
    call = "a close call" if f["close_call"] else "a clear lead"
    unproven = " It is unproven on the customer's source language." if f["winner_unproven"] else ""
    gap = f"{f['spikes']} spikes must settle the open technical questions" if f["spikes"] else "no spike is needed"
    return (f"Option {f['winner']} leads the trade study by {f['margin_points']} points ({call}).{unproven} "
            f"{gap[0].upper() + gap[1:]}, and {f['open_questions']} discovery questions remain for the customer.")


def narrate(f: dict, visitor: str = "") -> Reply:
    fallback = template(f)
    r = _call(NARRATE_SYSTEM, f"Facts: {json.dumps(f, sort_keys=True)}", visitor, 90)
    if not r.ok:
        return Reply(fallback, r.tier, r.label, True)
    if not r.text or len(r.text) > 600 or not _numbers(r.text) <= _numbers(json.dumps(f)):
        return Reply(fallback, r.tier, f"{r.label}: reply rejected (stated a number not in the facts), template shown", False)
    return r
