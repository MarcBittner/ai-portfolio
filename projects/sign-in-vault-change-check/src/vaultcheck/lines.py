"""Finds the line of a committed file that decides a finding."""

import functools
import re

from .files import CHANGES, CHANGES_DIR


@functools.cache
def _lines(path):
    return tuple(path.read_text(encoding="utf-8").splitlines())


def _block(lines, start):
    """Index range of the {...} block that opens on or after line `start`."""
    depth, opened = 0, False
    for i in range(start, len(lines)):
        depth += lines[i].count("{") - lines[i].count("}")
        opened = opened or "{" in lines[i]
        if opened and depth <= 0:
            return range(start, i + 1)
    return range(start, len(lines))


def find(change, file, opening, inside=None, note=""):
    """The first line in the block opened by `opening` that matches `inside`; else the opening line."""
    shared = file in ("services.json", "live/answers.json")
    path = CHANGES_DIR / file if shared else CHANGES_DIR / CHANGES[change][1] / file
    lines = _lines(path)
    for start, line in enumerate(lines):
        if re.search(opening, line):
            hit = start
            if inside:
                hit = next((i for i in _block(lines, start) if re.search(inside, lines[i])), None)
                if hit is None:
                    return {"file": file, "line": start + 1, "text": line.strip(), "note": "", "missing": True}
            return {"file": file, "line": hit + 1, "text": lines[hit].strip(), "note": note, "missing": False}
    return None


def whole(change, file):
    return list(_lines(CHANGES_DIR / CHANGES[change][1] / file))


def block(change, file, opening):
    lines = _lines(CHANGES_DIR / CHANGES[change][1] / file)
    for start, line in enumerate(lines):
        if re.search(opening, line):
            first = start
            while first and lines[first - 1].startswith("//"):
                first -= 1
            return [lines[i] for i in range(first, _block(lines, start)[-1] + 1)]
    return []
