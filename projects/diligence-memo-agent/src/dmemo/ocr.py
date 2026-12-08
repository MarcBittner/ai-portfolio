"""Scan simulation and repair.

A scanned page is a character grid rotated by a multiple of 90 degrees with
OCR-style digit/letter confusions. ``repair`` picks the rotation that reads as
English and undoes the confusions inside words. Numbers are left alone.
"""

import re
import textwrap

WIDTH = 64
COMMON = {
    "the", "of", "and", "to", "shall", "is", "in", "by", "this", "that", "for", "be",
    "lease", "rent", "tenant", "landowner", "section", "any", "with", "as", "per",
}
_TOKEN = re.compile(r"[a-z]+")


def rot_cw(lines: list[str]) -> list[str]:
    if not lines:
        return lines
    w = max(len(x) for x in lines)
    padded = [x.ljust(w) for x in lines]
    return ["".join(row[i] for row in reversed(padded)) for i in range(w)]


def _confuse(text: str) -> str:
    out, n_o, n_l = [], 0, 0
    for i, ch in enumerate(text):
        inside = 0 < i < len(text) - 1 and text[i - 1].isalpha() and text[i + 1].isalpha()
        if inside and ch == "o":
            n_o += 1
            ch = "0" if n_o % 3 == 0 else ch
        elif inside and ch == "l":
            n_l += 1
            ch = "1" if n_l % 4 == 0 else ch
        out.append(ch)
    return "".join(out)


def make_scan(text: str, quarter_turns: int = 1) -> dict:
    lines: list[str] = []
    for para in _confuse(text).split("\n"):
        lines.extend(textwrap.wrap(para, WIDTH, break_long_words=False) or [""])
    for _ in range(quarter_turns % 4):
        lines = rot_cw(lines)
    return {"scan": True, "grid": lines}


def _score(lines: list[str]) -> float:
    words = _TOKEN.findall(" ".join(lines).lower())
    return sum(w in COMMON for w in words) / max(len(words), 1)


_FIX_O = re.compile(r"(?<=[A-Za-z])0(?=[A-Za-z])")
_FIX_L = re.compile(r"(?<=[A-Za-z])1(?=[A-Za-z])")


def repair(page: dict, enabled: bool = True) -> tuple[str, dict]:
    """Return (text, info) for a raw page; plain pages pass through."""
    if "text" in page:
        return page["text"], {"scan": False, "rotation": 0, "repaired_chars": 0}
    grid = page["grid"]
    if not enabled:
        return "\n".join(x.rstrip() for x in grid), {
            "scan": True, "rotation": 0, "repaired_chars": 0, "repair": "off"}
    best, best_k, cur = grid, 0, grid
    best_s = _score(grid)
    for k in range(1, 4):
        cur = rot_cw(cur)
        s = _score(cur)
        if s > best_s:
            best, best_k, best_s = cur, k, s
    text = "\n".join(x.rstrip() for x in best)
    fixed, n1 = _FIX_O.subn("o", text)
    fixed, n2 = _FIX_L.subn("l", fixed)
    return fixed, {"scan": True, "rotation": (4 - best_k) % 4 * 90 or 0, "repaired_chars": n1 + n2}
