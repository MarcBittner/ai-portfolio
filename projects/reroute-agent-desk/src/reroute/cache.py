"""Semantic cache for read-only answers: near-identical wording hits, a different shipment or port never does."""
from collections import OrderedDict

from .agent import entities
from .retrieval import words

_store: OrderedDict[tuple, tuple[set[str], dict]] = OrderedDict()


def _key(question: str, switches: dict) -> tuple:
    e = entities(question)
    return (e["shipment"], tuple(e["ports"]), tuple(sorted(switches.items())))


def get(question: str, switches: dict) -> dict | None:
    mine, base = set(words(question)), _key(question, switches)
    for (*key, _), (seen, state) in _store.items():
        if tuple(key) == base and len(mine & seen) / (len(mine | seen) or 1) >= 0.8:
            return state
    return None


def put(question: str, switches: dict, state: dict) -> None:
    if state.get("kind") in ("lookup", "impact"):
        _store[(*_key(question, switches), question)] = (set(words(question)), state)
        while len(_store) > 200:
            _store.popitem(last=False)


def clear() -> None:
    _store.clear()
