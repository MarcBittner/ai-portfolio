"""Each line's hash covers the line before it, so a changed line no longer fits."""

import hashlib

START = "0" * 64


def _hash(previous, n, text):
    return hashlib.sha256(f"{previous}\n{n}\n{text}".encode()).hexdigest()


def chain(texts):
    lines, previous = [], START
    for n, text in enumerate(texts, 1):
        previous = _hash(previous, n, text)
        lines.append({"n": n, "text": text, "hash": previous})
    return lines


def verify(lines, last):
    """None when intact, the first line that does not fit, or 0 when only the end differs from the kept hash."""
    previous = START
    for n, line in enumerate(lines, 1):
        previous = _hash(previous, n, line["text"])
        if line["n"] != n or line["hash"] != previous:
            return n
    return None if previous == last else 0
