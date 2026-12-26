"""Reads the two files: the builds of a backing dataset, and the edits people made in the app."""
import csv
import io
import re
from datetime import UTC, datetime

MAX_ROWS, MAX_EDITS, MAX_COLUMNS = 3000, 2000, 20
EDIT_COLUMNS = ("edit_id", "edited_at", "edited_by", "key", "property", "value")


class Refused(ValueError):
    pass


def table(text: str, what: str, limit: int) -> tuple[list[str], list[dict]]:
    text = text.lstrip("\ufeff").strip("\r\n ")
    if not text:
        raise Refused(f"{what}: the text is empty.")
    if "\0" in text:
        raise Refused(f"{what}: this is not a text file.")
    try:
        lines = [r for r in csv.reader(io.StringIO(text)) if any(c.strip() for c in r)]
    except csv.Error as e:
        raise Refused(f"{what}: not a readable CSV file: {e}.") from e
    head = [h.strip() for h in lines[0]]
    if len(set(head)) != len(head) or "" in head:
        raise Refused(f"{what}: each column needs a name of its own.")
    if len(lines) - 1 > limit:
        raise Refused(f"{what}: {len(lines) - 1} lines, the limit is {limit}.")
    for n, r in enumerate(lines[1:], 2):
        if len(r) != len(head):
            raise Refused(f"{what}: line {n} has {len(r)} cells, the first line has {len(head)}.")
    return head, [dict(zip(head, (c.strip(" ") for c in r))) for r in lines[1:]]


def moment(text: str) -> datetime | None:
    """A point in time. A time without a zone counts as UTC."""
    if not re.match(r"\d{4}-\d{2}-\d{2}", text):
        return None
    try:
        t = datetime.fromisoformat(text)
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=UTC)


def read_builds(text: str, key: str) -> tuple[list[str], list[tuple[datetime, list[dict]]]]:
    head, rows = table(text, "Builds", MAX_ROWS)
    if head[0] != "build":
        raise Refused('Builds: the first column must be "build" and hold the time each build finished.')
    if key not in head[1:]:
        raise Refused(f'Builds: there is no key column "{key[:40]}".')
    if len(head) > MAX_COLUMNS + 2:
        raise Refused(f"Builds: at most {MAX_COLUMNS} columns besides build and key.")
    by_time = {}
    for n, r in enumerate(rows, 2):
        t = moment(r["build"])
        if t is None:
            raise Refused(f'Builds: line {n}: "{r["build"][:30]}" is not a time like 2026-03-05T02:00.')
        by_time.setdefault(t, []).append(r)
    if len(by_time) < 2:
        raise Refused("Builds: at least two are needed, the live one and the one from the branch.")
    for t, b in by_time.items():
        seen = set()
        for r in b:
            if not r[key] or r[key] in seen:
                raise Refused(f'Builds: in the build of {t:%Y-%m-%d %H:%M} the key "{r[key][:40]}" is blank or used twice. '
                              "The platform would refuse this build.")
            seen.add(r[key])
    return [h for h in head if h not in ("build", key)], sorted(by_time.items())


def read_edits(text: str, late: str = "") -> list[dict]:
    out, ids = [], set()
    for part, name in ((text, "Edits"), (late, "Later edits")):
        if name == "Later edits" and not part.strip():
            continue
        head, rows = table(part, name, MAX_EDITS)
        if missing := [c for c in EDIT_COLUMNS if c not in head]:
            raise Refused(f"{name}: the column {', '.join(missing)} is missing.")
        for n, r in enumerate(rows, 2):
            t = moment(r["edited_at"])
            if t is None:
                raise Refused(f'{name}: line {n}: "{r["edited_at"][:30]}" is not a time like 2026-03-05T14:30.')
            if not r["edit_id"] or r["edit_id"] in ids:
                raise Refused(f'{name}: line {n}: the edit id "{r["edit_id"][:40]}" is blank or used twice.')
            if not r["key"] or not r["property"]:
                raise Refused(f"{name}: line {n}: key and property are needed.")
            ids.add(r["edit_id"])
            out.append({c: r[c] for c in EDIT_COLUMNS} | {"t": t, "late": name == "Later edits"})
    if not out:
        raise Refused("Edits: there are none.")
    return sorted(out, key=lambda e: (e["t"], e["edit_id"]))
