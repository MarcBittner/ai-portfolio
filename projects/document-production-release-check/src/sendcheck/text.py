"""Word shingles, for finding one text inside another."""

import re

WORD = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*")
SIZE = 5


def words(text: str) -> list[str]:
    return WORD.findall(text.lower())


def shingles(text: str) -> set[tuple[str, ...]]:
    w = words(text)
    return {tuple(w[i : i + SIZE]) for i in range(len(w) - SIZE + 1)}


def own_text(text: str) -> str:
    """What the author wrote, without the quoted lines."""
    return "\n".join(line for line in text.split("\n") if not line.startswith(">"))


def unquoted(text: str) -> str:
    return "\n".join(line.lstrip("> ") for line in text.split("\n"))


def marked(text: str, shared: set) -> list[tuple[str, bool]]:
    """The text cut into pieces, each marked if it belongs to a shared run of words."""
    spans = [(m.start(), m.end()) for m in WORD.finditer(text.lower())]
    w = [text.lower()[a:b] for a, b in spans]
    hit = [False] * len(w)
    for i in range(len(w) - SIZE + 1):
        if tuple(w[i : i + SIZE]) in shared:
            hit[i : i + SIZE] = [True] * SIZE
    out: list[tuple[str, bool]] = []
    pos = 0
    i = 0
    while i < len(w):
        if not hit[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(w) and hit[j + 1]:
            j += 1
        a, b = spans[i][0], spans[j][1]
        if a > pos:
            out.append((text[pos:a], False))
        out.append((text[a:b], True))
        pos, i = b, j + 1
    if pos < len(text):
        out.append((text[pos:], False))
    return out
