"""Pick approved claims for a brief, then have a model (or the rule-built writer) assemble the piece."""
import json
import math
import re
from collections import Counter

from . import llm
from .checks import STOP, check_line, words
from .data import CHANNELS, SAFETY

SYSTEM = ("You plan a pharmaceutical promotional piece. Choose the approved claims that answer the brief and put them in reading order. "
          "Write a short subject and one short opening question. Neither may state a fact, name the product or mention results. "
          'Answer with JSON only, with the keys "subject" (string), "opening" (string) and "claim_ids" (list of the ids given below).')
NEUTRAL = {"hcp": ("For your practice", "Could this matter for someone you see?"),
           "patient": ("A conversation to have with your doctor", "Thinking about your next step?")}


def _vector(text: str, idf: dict) -> dict:
    counts = Counter(w for w in words(text) if w not in STOP)
    return {w: n * idf.get(w, 0.0) for w, n in counts.items()}


def retrieve(brief: str, audience: str, claims: dict, limit: int = 4) -> list[dict]:
    """TF-IDF cosine over the claims this audience may see; expired and withdrawn claims are never candidates."""
    pool = [c for c in claims.values() if c["status"] == "approved" and audience in c["audiences"]]
    docs = [set(words(c["topic"] + " " + c["text"])) for c in pool]
    idf = {w: math.log((1 + len(docs)) / (1 + sum(w in d for d in docs))) + 1 for d in docs for w in d}
    q = _vector(brief, idf)
    hits = []
    for c in pool:
        v = _vector(c["topic"] + " " + c["text"], idf)
        dot = sum(q[w] * v.get(w, 0.0) for w in q)
        norm = math.sqrt(sum(x * x for x in q.values())) * math.sqrt(sum(x * x for x in v.values()))
        if dot:
            hits.append({"claim_id": c["id"], "score": round(dot / norm, 3)})
    hits.sort(key=lambda h: (-h["score"], h["claim_id"]))
    return hits[:limit]


def parse(raw: str) -> dict:
    match = re.search(r"\{.*\}", raw, re.S)
    if not match:
        raise ValueError("no JSON in the answer")
    d = json.loads(match.group(0))
    return {"subject": str(d.get("subject", "")).strip()[:120], "opening": str(d.get("opening", "")).strip()[:200],
            "claim_ids": list(dict.fromkeys(str(x) for x in d["claim_ids"]))}


def assemble(channel: str, ids: list[str], claims: dict, subject: str, opening: str) -> tuple[dict, list[str]]:
    """Claim wording is copied from the library here, so a model cannot reword it. Its own two sentences are checked."""
    audience, budget = CHANNELS[channel]["audience"], CHANNELS[channel]["max_body"]
    neutral_subject, neutral_opening = NEUTRAL[audience]
    notes = []
    if not subject or check_line(-2, subject, None, audience, claims):
        notes, subject = notes + ["subject"] if subject else notes, neutral_subject
    if not opening or check_line(0, opening, None, audience, claims):
        notes, opening = notes + ["opening line"] if opening else notes, neutral_opening
    lines = []
    for cid in ids:
        if len(claims[cid]["text"]) <= budget:
            lines.append({"text": claims[cid]["text"], "claim_id": cid})
            budget -= len(claims[cid]["text"])
    if len(opening) <= budget:
        lines.insert(0, {"text": opening, "claim_id": None})
    return {"subject": subject, "lines": lines[:8]}, notes


def draft(brief: str, channel: str, claims: dict, visitor: str, use_model: bool) -> dict:
    audience = CHANNELS[channel]["audience"]
    hits = retrieve(brief, audience, claims)
    ids = [h["claim_id"] for h in hits] or [c for c in ("C-06", "C-03") if claims[c]["status"] == "approved"]
    author, note, subject, opening = "rule-built writer", "", "", ""
    if use_model:
        listing = "\n".join(f"{i}: {claims[i]['text']}" for i in ids)
        try:
            raw, label = llm.chat(SYSTEM, f"Channel: {CHANNELS[channel]['label']}. Reader: {'a prescriber' if audience == 'hcp' else 'a patient'}.\nBrief: {brief}\nApproved claims:\n{listing}", visitor, 200)
            plan = parse(raw)
            chosen = [i for i in plan["claim_ids"] if i in ids]
            if not chosen:
                raise ValueError("no usable claim id")
            ids, subject, opening, author = chosen, plan["subject"], plan["opening"], f"model ({label})"
        except llm.GatewayError as e:
            note = f"Model not used: {e}. The rule-built writer made this draft."
        except (ValueError, KeyError, TypeError, AttributeError):
            note = "The model's answer was not a usable plan. The rule-built writer made this draft."
    made, replaced = assemble(channel, ids, claims, subject, opening)
    if replaced:
        note = f"The model's {' and '.join(replaced)} failed the checks and was replaced with neutral wording."
    return {**made, "safety": SAFETY, "retrieved": hits, "author": author, "note": note}
