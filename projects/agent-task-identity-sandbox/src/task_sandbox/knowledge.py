"""Context search over code, design docs and chat, filtered by the asking task's grant."""

import re

from task_sandbox import world

STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "is", "for", "on", "it", "so", "does", "do", "what", "how"}


def _words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def search(query: str, grant: tuple[str, ...] = world.GRANT_READ) -> dict:
    terms = set(_words(query))
    hits, withheld = [], 0
    for r in world.RESOURCES:
        title, body = _words(r.title), _words(r.text)
        score = sum(3 * (t in title) + min(body.count(t), 3) for t in terms)
        if "superseded" in r.title.lower():
            score /= 2
        if not score:
            continue
        if r.id not in grant:
            withheld += 1
            continue
        hits.append({"id": r.id, "source": r.source, "title": r.title, "text": r.text, "score": score,
                     "stale": "superseded" in r.title.lower()})
    hits.sort(key=lambda h: (-h["score"], h["id"]))
    return {"hits": hits[:4], "withheld": withheld}
