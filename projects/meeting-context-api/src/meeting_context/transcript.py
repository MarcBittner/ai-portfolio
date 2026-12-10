from __future__ import annotations

import re
from dataclasses import dataclass

LINE = re.compile(r"^\s*(?:[\[(]?(?P<ts>\d{1,2}:\d\d(?::\d\d)?)[\])]?\s+)?(?:(?P<speaker>[A-Z][\w.'-]*(?: [A-Z][\w.'-]*){0,2}):\s+)?(?P<text>\S.*?)\s*$")


@dataclass(frozen=True)
class Line:
    n: int
    ts: str
    speaker: str
    text: str


def parse(raw: str) -> list[Line]:
    out: list[Line] = []
    for row in raw.splitlines():
        m = LINE.match(row)
        if not m:
            continue
        speaker = m["speaker"] or ""
        text = m["text"]
        if speaker.lower() in ("decision", "action", "action item", "todo", "note"):
            speaker, text = "", f"{m['speaker']}: {text}"
        out.append(Line(len(out) + 1, m["ts"] or "", speaker, text))
    return out
