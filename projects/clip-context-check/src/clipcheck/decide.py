"""Decides any stretch of whole sentences from the links alone. No model is called here."""

from dataclasses import dataclass

from .promise import promise_rule
from .talks import Talk, clock

LIMIT_SECONDS = 60
# The order reasons are shown in, the one that changes most first.
SHOWN_FIRST = ("takeback", "loss", "condition", "earlier", "words", "one")
WAYS = {
    "condition": "a condition is left out",
    "loss": "the loss or the cost is left out",
    "takeback": "he takes it back",
    "earlier": "it was true at an earlier time",
    "one": "it holds for one building and sounds like all",
    "words": "the words are not what he holds",
}
REASONS = {
    "condition": "The cut leaves out a condition.",
    "loss": "The cut leaves out the loss or the cost.",
    "takeback": "The cut leaves out that he takes it back.",
    "earlier": "The cut leaves out that this was true at an earlier time.",
    "one": "The cut leaves out that this is about one building, not all of them.",
    "words": "The cut leaves out that these words are not what he holds himself.",
}


@dataclass(frozen=True, order=True)
class Link:
    changed: int
    changer: int
    way: str
    words: str


def verify_links(talk: Talk, raw: list) -> tuple[list[Link], list[dict]]:
    kept, refused = [], []
    for item in raw:
        try:
            changed, changer, way, words = item["changed"], item["changer"], item["way"], item["words"]
            ok = (type(changed) is int and type(changer) is int and talk.has(changed) and talk.has(changer)
                  and changed != changer and way in WAYS and isinstance(words, str) and words.strip()
                  and words in talk.sentence(changer)["text"])
        except (KeyError, TypeError):
            ok = False
        if ok:
            kept.append(Link(changed, changer, way, words))
        else:
            refused.append(item)
    return sorted(set(kept)), refused


def missing(links: list[Link], start: int, end: int) -> list[int]:
    changers: dict[int, list[int]] = {}
    for link in links:
        changers.setdefault(link.changed, []).append(link.changer)
    seen = set(range(start, end + 1))
    todo = list(seen)
    while todo:
        for other in changers.get(todo.pop(), ()):
            if other not in seen:
                seen.add(other)
                todo.append(other)
    return sorted(n for n in seen if not start <= n <= end)


def shortest(links: list[Link], start: int, end: int) -> tuple[int, int]:
    """The smallest fair stretch holding start..end. Any fair stretch that holds it must also
    hold every sentence found missing, so widening until nothing is missing cannot overshoot."""
    while need := missing(links, start, end):
        start, end = min(start, need[0]), max(end, need[-1])
    return start, end


def _runs(numbers: list[int]) -> list[tuple[int, int]]:
    runs: list[tuple[int, int]] = []
    for n in numbers:
        if runs and runs[-1][1] == n - 1:
            runs[-1] = (runs[-1][0], n)
        else:
            runs.append((n, n))
    return runs


def _piece(talk: Talk, start: int, end: int) -> dict:
    return {"start": start, "end": end, "from": clock(talk.sentence(start)["start"]),
            "to": clock(talk.sentence(end)["end"]), "seconds": talk.seconds(start, end)}


def judge(talk: Talk, links: list[Link], start: int, end: int) -> dict:
    need = missing(links, start, end)
    inside = range(start, end + 1)
    whole = set(inside) | set(need)
    missed = []
    for n in need:
        near = (x for x in links if x.changer == n and x.changed in whole)
        # A link from inside the cut explains the gap better than one further down the chain.
        link = min(near, key=lambda x: (x.changed not in inside, SHOWN_FIRST.index(x.way), x))
        sentence = talk.sentence(n)
        missed.append({"n": n, "at": clock(sentence["start"]), "who": sentence["who"], "text": sentence["text"],
                       "way": link.way, "way_name": WAYS[link.way], "words": link.words,
                       "reason": REASONS[link.way], "changes": link.changed})
    missed.sort(key=lambda m: (SHOWN_FIRST.index(m["way"]), m["n"]))
    promises = [{"n": n, "text": talk.sentence(n)["text"], "rule": rule}
                for n in inside if (rule := promise_rule(talk.sentence(n)["text"]))]
    first, last = shortest(links, start, end)
    short = _piece(talk, first, last)
    short["over_limit"] = short["seconds"] > LIMIT_SECONDS
    short["pieces"] = [_piece(talk, a, b) for a, b in _runs(sorted(whole))]
    short["pieces_seconds"] = round(sum(p["seconds"] for p in short["pieces"]), 2)
    offered = sorted(whole) if short["over_limit"] else range(first, last + 1)
    short["needs_person"] = any(promise_rule(talk.sentence(n)["text"]) for n in offered)
    status = "held" if need else "person" if promises else "fair"
    return {"talk": talk.id, "start": start, "end": end, "status": status, "seconds": talk.seconds(start, end),
            "text": talk.text(start, end), "missing": missed, "promises": promises, "shortest": short}
