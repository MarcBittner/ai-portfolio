"""Plan documents and amendments as numbered sections and table rows."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path

MAX_CHARS = 60_000
FIELDS = ("Document", "Group", "Kind", "Options", "Adopted", "Effective")


class BadDocument(ValueError):
    pass


@dataclass(eq=False)
class Unit:
    """The smallest wording an amendment can replace: a section, or one row of a table."""
    key: str
    heading: str
    text: str
    doc: Document
    cells: dict[str, str] = field(default_factory=dict)
    label: str = ""

    @property
    def deleted(self) -> bool:
        return self.text.strip().lower().rstrip(".") in ("deleted", "this section is deleted")

    @property
    def basis(self) -> str:
        return f"{self.doc.name} | {self.key}"


@dataclass(eq=False)
class Document:
    name: str
    group: str
    kind: str
    options: list[str]
    adopted: str
    effective: str
    units: list[Unit] = field(default_factory=list)
    lines: list[tuple[str, Unit | None]] = field(default_factory=list)
    by_key: dict[str, Unit] = field(default_factory=dict)


def _day(value: str, name: str) -> str:
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise BadDocument(f'{name} "{value[:40]}" is not a date. Write it as 2026-07-01.') from None


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def parse(text: str) -> Document:
    if not text.strip():
        raise BadDocument("The document is empty.")
    if len(text) > MAX_CHARS:
        raise BadDocument(f"The document has {len(text):,} characters. The limit is {MAX_CHARS:,}.")
    head, _, _ = text.partition("\n## ")
    if text.startswith("## "):
        head = ""
    meta = {k.strip().title(): v.strip() for k, sep, v in (ln.partition(":") for ln in head.splitlines()) if sep}
    for name in ("Document", "Group", "Effective"):
        if not meta.get(name):
            raise BadDocument(f'The line "{name}: ..." is missing at the top.')
    kind = meta.get("Kind", "amendment").lower()
    if kind not in ("plan document", "amendment"):
        raise BadDocument('Kind must be "plan document" or "amendment".')
    effective = _day(meta["Effective"], "Effective")
    doc = Document(name=meta["Document"][:120], group=meta["Group"][:80], kind=kind,
                   options=[o.strip() for o in meta.get("Options", "").split(",") if o.strip()],
                   adopted=_day(meta["Adopted"], "Adopted") if meta.get("Adopted") else effective, effective=effective)
    if kind == "plan document" and not doc.options:
        raise BadDocument('A plan document needs the line "Options: ...", for example "Options: PPO, HDHP".')
    key = heading = ""
    header: list[str] = []
    seen: set[str] = set()
    body: Unit | None = None
    for raw in text.splitlines()[len(head.splitlines()):]:
        line = raw.strip()
        if not line or re.fullmatch(r"\|[\s:|-]+\|?", line):
            continue
        if line.startswith("## "):
            m = re.match(r"## +(\d+(?:\.\d+)*)\.? +(.+)", line)
            if not m:
                raise BadDocument(f'"{line[:60]}" needs a section number, as in "## 3.1 Physical therapy".')
            key, heading, header, body = m[1], m[2], [], None
            if key in seen:
                raise BadDocument(f"Section {key} appears twice.")
            seen.add(key)
            doc.lines.append((f"{key} {heading}", None))
        elif line.startswith("|"):
            cells = _cells(line)
            if not header:
                header = cells
                doc.lines.append((line, None))
                continue
            if len(cells) != len(header):
                raise BadDocument(f'Section {key}: "{line[:60]}" has {len(cells)} columns, its table has {len(header)}.')
            row = Unit(f"{key}/{cells[0].lower()}", heading, line, doc, dict(zip(header[1:], cells[1:], strict=True)), cells[0])
            if row.key in seen:
                raise BadDocument(f'Section {key}: the row "{cells[0]}" appears twice.')
            seen.add(row.key)
            doc.units.append(row)
            doc.lines.append((line, row))
        elif key:
            if body is None:
                body = Unit(key, heading, line, doc)
                doc.units.append(body)
            else:
                body.text += " " + line
            doc.lines.append((line, body))
    if not doc.units:
        raise BadDocument('No section found. A section starts with a line like "## 3.1 Physical therapy" and has text.')
    doc.by_key = {u.key: u for u in doc.units}
    return doc


@lru_cache
def sample_documents() -> tuple[Document, ...]:
    return tuple(parse(p.read_text()) for p in sorted((Path(__file__).parent / "plans").glob("*.txt"), key=_order))


def _order(path: Path) -> tuple[bool, str]:
    return "amendment" in path.stem, path.stem


def new_amendment() -> str:
    return (Path(__file__).parent / "new-amendment.txt").read_text()
