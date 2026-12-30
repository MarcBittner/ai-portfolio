"""Timing and plain-speech checks for a narrated lesson of about six minutes."""
from __future__ import annotations

import re

WORDS_PER_MINUTE = 140
LONG_SENTENCE = 25

SAMPLE = """## Cold open
It is three in the morning. Checkout is failing, and your AI agent is already typing. The next command it wants to run is kubectl delete. Do you let it?

## The idea
An agent is a fast new colleague with no memory of your last outage. You would not give that colleague your admin key on day one. You would let them look, ask before they change anything, and stop them before they destroy something.

## Three answers
Every command gets one of three answers. Allow means run it now. Ask means wait for a person. Block means never. Rules are read from the top, and the first match wins.

## The trap
Here is the mistake almost everyone makes first. You allow every kubectl get, because reading is safe. Then the agent reads a secret. That was a get too. So the narrow rule has to sit above the wide one.

## Your turn
In the lab you write the rules. The checks try the commands you saw, and some you did not. When all of them pass, read the rule that saved you, and say out loud why it sits where it does.
"""


def review(text: str) -> dict:
    sections, name, words = [], "Start", 0
    for line in text.splitlines():
        if line.startswith("## "):
            if words:
                sections.append((name, words))
            name, words = line[3:].strip() or "Section", 0
        else:
            words += len(line.split())
    if words:
        sections.append((name, words))
    total = sum(w for _, w in sections)
    body = " ".join(line for line in text.splitlines() if not line.startswith("#"))
    long = [s.strip() for s in re.split(r"(?<=[.!?])\s+", body) if len(s.split()) > LONG_SENTENCE]
    minutes = total / WORDS_PER_MINUTE
    notes = []
    if minutes > 6.5:
        notes.append("Over six minutes: split the lesson.")
    elif minutes < 4:
        notes.append("Room left: about six minutes is the aim, so there is time for a demo walk-through.")
    if "lab" not in body.lower():
        notes.append("The lesson never sends the learner to the lab.")
    first = re.split(r"(?<=[.!?])\s+", body.strip())[0] if body.strip() else ""
    if len(first.split()) > 15:
        notes.append("The first sentence is long for an opening.")
    return {"words": total, "minutes": round(minutes, 1), "sections": [{"name": n, "seconds": round(w * 60 / WORDS_PER_MINUTE)} for n, w in sections], "long": long, "notes": notes}
