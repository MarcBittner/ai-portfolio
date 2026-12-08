"""Synthetic activity library for a fictional family learning app."""
from __future__ import annotations

import re

DOCS = {
    "A1": ("Counting with snacks", "Counting practice for ages 3 to 5: line up ten crackers, count them aloud together, "
           "eat one and count again. Stop after ten minutes."),
    "A2": ("Letter sound hunt", "Letter sounds for ages 4 to 6: pick one sound such as mmm and walk the house finding "
           "three things that start with it. Say the sound, not the letter name."),
    "A3": ("Shape walk", "Shapes for ages 3 to 5: on a short walk, spot circles, squares and triangles in windows, "
           "wheels and signs. Let the child name each one first."),
    "A4": ("Story retell", "Reading comprehension for ages 5 to 7: after a picture book, ask what happened first, next "
           "and last. Draw the three scenes together."),
    "A5": ("Calm-down breathing", "Big feelings for ages 3 to 7: breathe in while raising your arms like balloons and out "
           "while lowering them, five times. Practise when calm."),
    "A6": ("Kitchen measuring", "Measuring and fractions for ages 6 to 8: bake with cups and half cups and ask how many "
           "halves fill one cup. An adult handles the oven."),
}
_COMMON = ("a an and the to of for my is are i it with how do can what we at on in her his their child kid year old ages "
           "help some ideas idea activity activities practice please should")
_STOP = set(_COMMON.split())


def tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z]+", text.lower())
    return {w[:-1] if w.endswith("s") and len(w) > 3 else w for w in words if w not in _STOP}


def retrieve(question: str, k: int = 2) -> list[dict]:
    q = tokens(question)
    scored = []
    for i, (title, body) in DOCS.items():
        score = len(q & tokens(body)) + 2 * len(q & tokens(title))
        if score >= 2:
            scored.append({"id": i, "title": title, "text": body, "score": score})
    return sorted(scored, key=lambda d: (-d["score"], d["id"]))[:k]
