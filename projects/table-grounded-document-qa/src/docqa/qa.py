"""Answer a question from parsed tables and cite the cells used, or decline."""

import math
import re
from dataclasses import dataclass, field

from .layout import Line
from .tables import Parsed, Row, Table

_STOP = set(("a an and are at be by did do dollars for from had has have how in is it many much of on our per the to was we were "  # noqa: SIM905
             "what which who whose with between difference across spend spent").split())
_PERIOD = re.compile(r"\b(q[1-4]|budget|\d{4}|fy)\b")


def tokens(text: str) -> list[str]:
    return [t[:-1] if len(t) > 3 and t.endswith("s") and not t.endswith("ss") else t
            for t in re.findall(r"[a-z]+\d*|\d+", text.lower()) if t not in _STOP]


@dataclass
class Citation:
    page: int
    box: list[float]
    text: str


@dataclass
class Answer:
    value: float | None
    display: str
    reason: str
    citations: list[Citation] = field(default_factory=list)
    steps: list[str] = field(default_factory=list)


def _declined(why: str, steps: list[str]) -> Answer:
    return Answer(None, "Not answered", why, steps=steps + [why])


def fmt(value: float) -> str:
    return f"{value:,.0f}" if value == int(value) else f"{value:,.2f}"


def _row_matches(question: str, parsed: Parsed) -> list[tuple[Table, Row]]:
    q = " " + " ".join(tokens(question)) + " "
    found = []
    for t in parsed.tables:
        for r in t.rows:
            words = tokens(r.label)
            if r.total or not words:
                continue
            if " " + " ".join(words) + " " in q:
                found.append((len(words), t, r))
    return [(t, r) for _, t, r in sorted(found, key=lambda f: -f[0])]


def _column(question: str, table: Table) -> tuple[int | None, str]:
    asked = set(tokens(question))
    periods = set(_PERIOD.findall(question.lower()))
    scores = []
    for i, name in enumerate(table.columns):
        have = set(tokens(name))
        missing = {p for p in periods if p not in have and not (p.isdigit() and not any(h.isdigit() for h in have))}
        scores.append((-1.0 if missing else len(asked & have), i))
    best = max(s for s, _ in scores)
    if best <= 0:
        return None, "no column heading matches the question"
    picks = [i for s, i in scores if s == best]
    if len(picks) > 1:
        return None, "more than one column fits: " + ", ".join(table.columns[i] for i in picks)
    return picks[0], ""


def _cite(table: Table, row: Row, col: int) -> Citation:
    v = row.values[col]
    return Citation(v.page, v.cell.box, f"{row.label} | {table.columns[col]} | {v.cell.text}")


def _from_prose(question: str, prose: list[Line], steps: list[str]) -> Answer:
    asked = set(tokens(question))
    best, line = 0.0, None
    for ln in prose:
        score = len(asked & set(tokens(ln.text))) / max(len(asked), 1)
        if score > best:
            best, line = score, ln
    if line is None or best < 0.6:
        return _declined("No table row, column or sentence in this document supports an answer.", steps)
    found = re.search(r"(?<![\w,])\d[\d,]*(\.\d+)?", line.text)
    if not found:
        return _declined("The closest sentence states no number.", steps)
    value = float(found.group().replace(",", ""))
    box = [round(line.cells[0].x0, 1), round(line.top, 1), round(line.cells[-1].x1, 1), round(line.cells[0].bottom, 1)]
    return Answer(value, fmt(value), "Read from a sentence outside the tables.", [Citation(line.page, box, line.text)],
                  steps + [f"No table matched; used the sentence on page {line.page}."])


def answer(question: str, parsed: Parsed) -> Answer:
    lowered = question.lower()
    steps: list[str] = []
    rows = _row_matches(question, parsed)
    wants_total = bool(re.search(r"\b(total|all sites|combined|overall)\b", lowered))
    if not rows and wants_total:
        for t in parsed.tables:
            total = next((r for r in t.rows if r.total), None)
            if total and _column(question, t)[0] is not None:
                rows = [(t, total)]
                break
    if not rows:
        return _from_prose(question, parsed.prose, ["No table row is named in the question."])
    compare = "difference between" in lowered or "difference in" in lowered
    if compare:
        rows = rows[:2]
        if len(rows) < 2 or rows[0][0] is not rows[1][0]:
            return _declined("A difference needs two rows of one table.", steps)
    else:
        rows = rows[:1]
    table = rows[0][0]
    col, why = _column(question, table)
    steps.append(f"Table: {table.title or 'untitled'} (page {', '.join(map(str, table.pages))})")
    if col is None:
        return _declined(why[0].upper() + why[1:] + ".", steps)
    if any(col not in r.values for _, r in rows):
        return _declined("That cell is empty.", steps)
    steps.append(f"Row: {' and '.join(r.label for _, r in rows)}. Column: {table.columns[col]}")
    values = [r.values[col].number for _, r in rows]
    value = abs(values[0] - values[1]) if compare else values[0]
    if compare:
        steps.append(f"Difference: |{fmt(values[0])} - {fmt(values[1])}| = {fmt(value)}")
    if table.scale != 1:
        value *= table.scale
        steps.append(f"Units: {table.units} so x {table.scale:,}")
    reason = "Read from the table cells marked on the page."
    for _, r in rows:
        if r.label.endswith("*"):
            note = next((n for p, n in parsed.notes if p == r.page), None)
            if note:
                reason += f" Footnote on this row: {note.lstrip('* ')}"
                steps.append("Footnote attached: " + note)
    if not math.isfinite(value):
        return _declined("The cell is not a finite number.", steps)
    return Answer(value, fmt(value), reason, [_cite(table, r, col) for _, r in rows], steps)


def flat_answer(question: str, pages: list[str]) -> Answer:
    """The baseline: pick the best-matching line of extracted text and read a number off it."""
    asked = set(tokens(question))
    best, pick = 0.0, None
    for number, text in enumerate(pages, 1):
        lines = text.splitlines()
        for i, ln in enumerate(lines):
            score = len(asked & set(tokens(ln))) / max(len(asked), 1)
            if score > best:
                best, pick = score, (number, lines, i)
    if pick is None or best < 0.2:
        return Answer(None, "Not answered", "No line of text matches.")
    page, lines, i = pick
    numbers = re.findall(r"(?<![A-Za-z\d,])\d[\d,]*(?:\.\d+)?", lines[i])
    if not numbers:
        return Answer(None, "Not answered", "The closest line states no number.", steps=[lines[i]])
    quarter = re.search(r"\bq([1-4])\b", question.lower())
    index = min(int(quarter.group(1)) - 1, len(numbers) - 1) if quarter else 0
    value = float(numbers[index].replace(",", ""))
    return Answer(value, fmt(value), f"Page {page}, read from the line of text: {lines[i]}", steps=[lines[i]])
