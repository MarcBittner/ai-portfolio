"""Finds the written rule for a question and reads its number. A superseded revision is never used, even if it ranks first."""

import math
import re
from collections import Counter

from .site import PROCEDURES, Section

QUESTIONS = {
    "exclusion_m": ("blast exclusion zone haul roads radius close", r"exclusion radius is (\d+) m\b"),
    "close_before": ("roads close minutes before blast", r"close (\d+) minutes before"),
    "open_after": ("roads open minutes after blast", r"open (\d+) minutes after"),
    "clay_limit": ("clay limit crusher feed percent", r"at or below (\d+) percent"),
    "dispatcher_moves": ("how many trucks may the dispatcher move", r"up to (\d+) trucks"),
}


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z]+", text.lower())


def rank(question: str, sections: tuple[Section, ...] = PROCEDURES) -> list[tuple[Section, float]]:
    """BM25 over title and text."""
    bodies = [Counter(_words(f"{s.title} {s.text}")) for s in sections]
    mean = sum(b.total() for b in bodies) / len(bodies)
    scores = []
    for section, body in zip(sections, bodies, strict=True):
        score = 0.0
        for word in set(_words(question)):
            holding = sum(word in b for b in bodies)
            if holding:
                rarity = math.log(1 + (len(bodies) - holding + 0.5) / (holding + 0.5))
                score += rarity * body[word] * 2.5 / (body[word] + 1.5 * (0.25 + 0.75 * body.total() / mean))
        scores.append((section, score))
    return sorted(scores, key=lambda pair: -pair[1])


def look_up(key: str, sections: tuple[Section, ...] = PROCEDURES) -> dict:
    question, pattern = QUESTIONS[key]
    ranked = [(s, score) for s, score in rank(question, sections) if score > 0]
    passed_over = []
    for section, _ in ranked:
        found = re.search(pattern, section.text)
        if not found:
            continue
        if not section.in_force:
            passed_over.append({"doc": section.doc, "revision": section.revision, "value": int(found[1])})
            continue
        return {"key": key, "value": int(found[1]), "doc": section.doc, "revision": section.revision,
                "quote": found[0], "passed_over": passed_over}
    raise LookupError(f"No procedure in force answers '{question}'.")
