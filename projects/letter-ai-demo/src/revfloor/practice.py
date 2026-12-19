"""Practice-call engine: reads each seller line, moves the buyer's mood, picks a reply and keeps a scorecard. No model."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .data import Persona

_DISCOVERY_WORDS = re.compile(r"\b(how|what|why|tell me|walk me|help me understand|who|when|which)\b", re.I)
_ACK = re.compile(r"understand|hear you|makes sense|fair|reasonable|appreciate|sounds like|that is a good point|you are right", re.I)
_EVIDENCE = re.compile(r"customer|case study|pilot|percent|%|weeks|reduced|saved|benchmark|for example|similar|\d", re.I)
_NEXT = re.compile(r"next step|schedule|calendar|follow up|send you|working session|trial|propose|book|set up|thirty minutes|30 minutes", re.I)
_PUSHY = re.compile(r"you need to|you must|sign today|limited time|discount if you|just trust|everyone is buying|last chance", re.I)

PASS_SCORE = 75


@dataclass
class Turn:
    seller: str
    buyer: str
    intents: list[str]
    mood: int


@dataclass
class Session:
    persona_id: str
    turns: list[Turn] = field(default_factory=list)
    mood: int = 40
    objections_raised: int = 0
    answered: int = 0
    ack_before_evidence: int = 0
    pending_ack: bool = False
    fact_idx: int = 0

    def counts(self) -> dict[str, int]:
        c = {"discovery": 0, "ack": 0, "evidence": 0, "next": 0, "pushy": 0, "ramble": 0, "premature": 0}
        for t in self.turns:
            for i in t.intents:
                if i in c:
                    c[i] += 1
        return c


def classify(text: str) -> list[str]:
    out = []
    if "?" in text and _DISCOVERY_WORDS.search(text):
        out.append("discovery")
    if _ACK.search(text):
        out.append("ack")
    if _EVIDENCE.search(text):
        out.append("evidence")
    if _NEXT.search(text):
        out.append("next")
    if _PUSHY.search(text):
        out.append("pushy")
    if len(text.split()) > 80:
        out.append("ramble")
    return out


def talk_share(s: Session) -> float:
    mine = sum(len(t.seller.split()) for t in s.turns)
    theirs = sum(len(t.buyer.split()) for t in s.turns)
    return mine / (mine + theirs) if mine + theirs else 0.0


def _pick(options: list[str], n: int) -> str:
    return options[n % len(options)]


def respond(s: Session, p: Persona, seller_text: str) -> Turn:
    intents = classify(seller_text)
    n = len(s.turns)
    delta = 0
    if "discovery" in intents:
        delta += 8
    if "ack" in intents:
        delta += 6
        s.pending_ack = True
    if "evidence" in intents:
        if s.pending_ack:
            delta += 6
            s.ack_before_evidence += 1
            s.pending_ack = False
        else:
            delta += 2
    if "next" in intents:
        if s.mood >= 50:
            delta += 5
        else:
            delta -= 3
            intents.append("premature")
    if "pushy" in intents:
        delta -= 15
    if "ramble" in intents:
        delta -= 6
    if not set(intents) - {"ramble"}:
        delta -= 2
    s.mood = max(0, min(100, s.mood + delta))

    r = p.reactions
    if "pushy" in intents:
        reply = _pick(r["pushy"], n)
    elif "next" in intents and s.mood >= 50:
        reply = _pick(r["next_ok"], n)
    elif "premature" in intents:
        reply = _pick(r["next_early"], n)
    elif "discovery" in intents:
        fact = p.facts[s.fact_idx % len(p.facts)]
        s.fact_idx += 1
        reply = f"{_pick(r['discovery'], n)} {fact}"
    elif "evidence" in intents and "ack" in intents:
        reply = _pick(r["evidence"], n)
    elif "ack" in intents:
        reply = _pick(r["ack"], n)
    elif "ramble" in intents:
        reply = _pick(r["ramble"], n)
    else:
        reply = _pick(r["none"], n)

    due = s.objections_raised < len(p.objections) and n in (1, 3, 5) and "pushy" not in intents
    if due and not ("next" in intents and s.mood >= 50):
        reply += " " + p.objections[s.objections_raised]
        s.objections_raised += 1
    turn = Turn(seller_text, reply, intents, s.mood)
    s.turns.append(turn)
    return turn


def scorecard(s: Session) -> list[dict]:
    c = s.counts()
    share = talk_share(s)
    raised = s.objections_raised
    return [
        {"id": "discovery", "label": "Ask open questions", "target": "3 or more", "value": c["discovery"], "max": 3,
         "ok": c["discovery"] >= 3, "weight": 25},
        {"id": "ack", "label": "Acknowledge before you answer", "target": "2 or more", "value": s.ack_before_evidence, "max": 2,
         "ok": s.ack_before_evidence >= 2, "weight": 20},
        {"id": "evidence", "label": "Back claims with a number or a customer", "target": "2 or more", "value": c["evidence"], "max": 2,
         "ok": c["evidence"] >= 2, "weight": 20},
        {"id": "next", "label": "Ask for a next step once trust is built", "target": "1, not before mood 50",
         "value": 1 if (c["next"] - c["premature"]) >= 1 else 0, "max": 1, "ok": (c["next"] - c["premature"]) >= 1, "weight": 15},
        {"id": "listen", "label": "Let the buyer talk", "target": "under 55 percent of words",
         "value": round(share * 100), "max": 100, "ok": bool(s.turns) and share < 0.55, "weight": 10, "invert": True,
         "raised": raised},
        {"id": "respect", "label": "No pressure tactics", "target": "none", "value": c["pushy"], "max": 1,
         "ok": c["pushy"] == 0 and bool(s.turns), "weight": 10, "invert": True},
    ]


def final_result(s: Session) -> dict:
    card = scorecard(s)
    total = sum(x["weight"] for x in card if x["ok"])
    pushy = s.counts()["pushy"]
    passed = total >= PASS_SCORE and pushy == 0 and s.mood >= 50
    notes: list[str] = []
    for t in s.turns:
        if "pushy" in t.intents:
            notes.append(f'Pressure: "{_clip(t.seller)}" made the buyer pull back.')
            break
    for t in s.turns:
        if "discovery" in t.intents and "ack" in t.intents:
            notes.append(f'Strong: "{_clip(t.seller)}" acknowledged and then asked.')
            break
    for t in s.turns:
        if "premature" in t.intents:
            notes.append(f'Too early: "{_clip(t.seller)}" asked for time before the buyer was ready (mood {t.mood}).')
            break
    for x in card:
        if not x["ok"]:
            notes.append(f'To work on: {x["label"].lower()} (target {x["target"]}, you had {x["value"]}).')
    return {"score": total, "passed": passed, "mood": s.mood, "turns": len(s.turns), "notes": notes, "scorecard": card}


def _clip(t: str, n: int = 90) -> str:
    return t if len(t) <= n else t[: n - 1].rstrip() + "…"
