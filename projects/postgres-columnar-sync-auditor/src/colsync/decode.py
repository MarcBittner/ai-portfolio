"""Parser for the text output of Postgres's built-in test_decoding plugin."""

from __future__ import annotations

import re
from dataclasses import dataclass

# test_decoding marks a large value an UPDATE did not touch instead of resending it.
UNCHANGED = object()

_HEAD = re.compile(r"^table (\S+?)\.(\S+?): (INSERT|UPDATE|DELETE): ", re.S)
_NAME = re.compile(r" *([A-Za-z_][A-Za-z0-9_]*)\[([^\]]*(?:\[\])?)\]:")
_INTS = {"smallint", "integer", "bigint"}


@dataclass
class Change:
    lsn: int
    op: str
    table: str
    values: dict


def lsn_int(lsn: str) -> int:
    hi, lo = lsn.split("/")
    return (int(hi, 16) << 32) | int(lo, 16)


def parse(lsn: int, data: str) -> Change | None:
    head = _HEAD.match(data)
    if not head:
        return None
    values: dict = {}
    pos = head.end()
    while pos < len(data):
        name = _NAME.match(data, pos)
        if not name:
            raise ValueError(f"unreadable change at offset {pos}: {data[pos:pos + 60]!r}")
        pos = name.end()
        if data[pos] == "'":
            end = pos + 1
            while True:
                end = data.index("'", end)
                if data[end + 1:end + 2] != "'":
                    break
                end += 2
            raw: object = data[pos + 1:end].replace("''", "'")
            pos = end + 1
        else:
            end = data.find(" ", pos)
            end = len(data) if end < 0 else end
            token = data[pos:end]
            pos = end
            if token == "null":
                raw = None
            elif token == "unchanged-toast-datum":
                raw = UNCHANGED
            elif name[2] in _INTS:
                raw = int(token)
            else:
                raw = token
        values[name[1]] = raw
    return Change(lsn, head[3][0], head[2], values)
