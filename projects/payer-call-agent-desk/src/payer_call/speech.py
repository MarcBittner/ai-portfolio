"""Spoken-form helpers: money amounts (digits or words), dates, digit-word runs."""
from __future__ import annotations

import re

_UNITS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
_TENS = {w: 10 * (i + 2) for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}
_NUM_WORD = "|".join(sorted([*_UNITS, *_TENS, "hundred", "thousand", "and"], key=len, reverse=True))
_MONTHS = {m: i + 1 for i, m in enumerate("january february march april may june july august september october november december".split())}
_DIGIT_WORDS = {"zero": "0", "oh": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9"}


def words_to_int(text: str) -> int | None:
    total, cur, seen = 0, 0, False
    for w in text.lower().replace("-", " ").split():
        if w == "and":
            continue
        if w in _UNITS:
            cur += _UNITS[w]
        elif w in _TENS:
            cur += _TENS[w]
        elif w == "hundred":
            cur = max(cur, 1) * 100
        elif w == "thousand":
            total += max(cur, 1) * 1000
            cur = 0
        else:
            return None
        seen = True
    return total + cur if seen else None


_DIGIT_MONEY = re.compile(r"\$\s?(\d[\d,]*(?:\.\d{1,2})?)|(\d[\d,]*(?:\.\d{1,2})?)\s+dollars?(?:\s+and\s+(\d{1,2})\s+cents)?", re.I)
_WORD_MONEY = re.compile(rf"\b((?:(?:{_NUM_WORD})[\s-]+)*(?:{_NUM_WORD}))\s+dollars?(?:\s+and\s+((?:(?:{_NUM_WORD})[\s-]+)*(?:{_NUM_WORD}))\s+cents)?", re.I)


def money_values(text: str) -> list[tuple[float, int]]:
    """Every dollar amount in `text` as (value, position), digits or spoken words."""
    out: list[tuple[float, int]] = []
    for m in _DIGIT_MONEY.finditer(text):
        raw = m.group(1) or m.group(2)
        v = float(raw.replace(",", ""))
        if m.group(3):
            v += int(m.group(3)) / 100
        out.append((round(v, 2), m.start()))
    for m in _WORD_MONEY.finditer(text):
        whole = words_to_int(m.group(1))
        if whole is None:
            continue
        cents = words_to_int(m.group(2)) if m.group(2) else 0
        out.append((round(whole + (cents or 0) / 100, 2), m.start()))
    return sorted(out, key=lambda x: x[1])


_DATE_NUM = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
_DATE_WORDS = re.compile(r"\b(" + "|".join(_MONTHS) + r")\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", re.I)


def find_dates(text: str) -> list[str]:
    found: list[tuple[int, str]] = []
    for m in _DATE_NUM.finditer(text):
        found.append((m.start(), f"{int(m.group(3)):04d}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"))
    for m in _DATE_WORDS.finditer(text):
        found.append((m.start(), f"{int(m.group(3)):04d}-{_MONTHS[m.group(1).lower()]:02d}-{int(m.group(2)):02d}"))
    return [d for _, d in sorted(found)]


def digit_word_runs(text: str, min_len: int = 6) -> list[tuple[int, int]]:
    """Spans of spoken digits ('zero three zero three seven one') of at least `min_len` digits."""
    spans: list[tuple[int, int]] = []
    tokens = list(re.finditer(r"[A-Za-z]+|\d", text))
    i = 0
    while i < len(tokens):
        j = i
        while j < len(tokens) and (tokens[j].group().lower() in _DIGIT_WORDS or tokens[j].group().isdigit()):
            j += 1
        if j - i >= min_len:
            spans.append((tokens[i].start(), tokens[j - 1].end()))
        i = max(j, i + 1)
    return spans
