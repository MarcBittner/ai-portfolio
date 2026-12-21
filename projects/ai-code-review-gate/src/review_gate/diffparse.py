from __future__ import annotations

import re
from dataclasses import dataclass, field

HUNK = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")


@dataclass
class FileDiff:
    path: str
    added: list[tuple[int, str]] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)


def parse(diff: str) -> list[FileDiff]:
    files: list[FileDiff] = []
    cur: FileDiff | None = None
    n = 0
    for raw in diff.splitlines():
        if raw.startswith("+++ "):
            cur = FileDiff(raw[4:].removeprefix("b/").strip())
            files.append(cur)
        elif raw.startswith("--- ") or raw.startswith("diff "):
            continue
        elif (m := HUNK.match(raw)):
            n = int(m.group(2))
        elif cur is None:
            continue
        elif raw.startswith("+"):
            cur.added.append((n, raw[1:]))
            n += 1
        elif raw.startswith("-"):
            cur.removed.append(raw[1:])
        else:
            n += 1
    return files


def annotate(diff: str, findings: list[dict]) -> list[dict]:
    flagged: dict[tuple[str, int], list[str]] = {}
    for f in findings:
        if f.get("line"):
            flagged.setdefault((f["path"], f["line"]), []).append(f["rule"])
    out, path, n = [], "", 0
    for raw in diff.splitlines():
        if raw.startswith("+++ "):
            path = raw[4:].removeprefix("b/").strip()
            out.append({"t": "hdr", "text": raw})
        elif raw.startswith(("--- ", "diff ")):
            out.append({"t": "hdr", "text": raw})
        elif (m := HUNK.match(raw)):
            n = int(m.group(2))
            out.append({"t": "hdr", "text": raw})
        elif raw.startswith("+"):
            out.append({"t": "add", "n": n, "text": raw, "rules": flagged.get((path, n), [])})
            n += 1
        elif raw.startswith("-"):
            out.append({"t": "del", "text": raw})
        else:
            out.append({"t": "ctx", "n": n, "text": raw})
            n += 1
    return out
