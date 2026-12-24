"""Runs guardrail regexes with RE2, through DuckDB.

RE2 runs in linear time, so a visitor's pattern cannot hang the shared app, and it refuses
lookaround, which Bedrock's regex filter does not support either.
"""

from __future__ import annotations

import re
import threading
from functools import lru_cache

import duckdb

from .model import InputError

_db = duckdb.connect(":memory:", config={"threads": 1, "memory_limit": "64MB"})
_lock = threading.Lock()


@lru_cache(maxsize=4096)
def matches(pattern: str, text: str) -> tuple[str, ...]:
    if not 1 <= len(pattern) <= 500:
        raise InputError("A regex has to be 1 to 500 characters long.")
    try:
        with _lock:
            [found] = _db.execute("select regexp_extract_all(?, ?)", [text, pattern]).fetchone()
    except duckdb.Error as exc:
        raise InputError(f"The pattern {pattern} does not run: {str(exc).splitlines()[0]}") from None
    return tuple(m for m in found if m)


def spans(text: str, needles) -> list[tuple[int, int]]:
    out = []
    for n in needles:
        if n:
            out += [m.span() for m in re.finditer(re.escape(n), text)]
    return sorted(out)


def exposed(text: str, sensitive: str, masked: list[str]) -> bool:
    """True when any part of any occurrence of the value would still be readable."""
    covered = set()
    for a, b in spans(text, masked):
        covered.update(range(a, b))
    return any(not covered.issuperset(range(a, b)) for a, b in spans(text, [sensitive]))
