"""A picked sentence is kept only when it stands word for word in the page it names, and the search
for that need found that page."""
from __future__ import annotations

import json

from manualdesk import corpus


def claims_in(reply: str) -> list:
    start, end = reply.find("{"), reply.rfind("}")
    try:
        claims = json.loads(reply[start : end + 1])["claims"]
    except (ValueError, KeyError, TypeError):
        return []
    return claims if isinstance(claims, list) else []


def verify(claims: list, pages: dict, found: list[set]) -> tuple[list[dict], int]:
    kept, dropped = [], 0
    for c in claims:
        try:
            need, number, sentence = c["need"], c["page"], c["sentence"]
            good = (
                type(need) is int and 1 <= need <= len(found)
                and type(number) is int and number in found[need - 1]
                and sentence in corpus.sentences(pages[number])
            )
        except (KeyError, TypeError):
            good = False
        if good:
            kept.append({"need": need, "page": number, "sentence": sentence})
        else:
            dropped += 1
    return kept, dropped
