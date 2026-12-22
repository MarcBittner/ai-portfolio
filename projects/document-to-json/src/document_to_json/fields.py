"""Read labelled values out of document text without guessing."""

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

MONEY = r"\$?\s*(-?\d{1,3}(?:,\d{3})+\.\d{2}|-?\d+\.\d{2})"
DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%B %d, %Y", "%b %d, %Y", "%d %B %Y")


@dataclass
class Field:
    value: object = None
    line: int | None = None
    problem: str | None = None


def to_money(text: str) -> Decimal:
    return Decimal(text.replace(",", ""))


def to_date(text: str) -> date | None:
    """Return None for 03/04/2026 style dates, which read two ways."""
    text = text.strip()
    slashed = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", text)
    if slashed:
        first, second = int(slashed[1]), int(slashed[2])
        if first <= 12 and second <= 12 and first != second:
            return None
    for fmt in (*DATE_FORMATS, "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def find(lines: list[str], label: str, pattern: str = r"(.+?)") -> Field:
    """Find `label: value`. Two different values are a problem, not a choice."""
    matcher = re.compile(rf"^\s*(?:{label})\s*[:#]?\s*{pattern}\s*$", re.IGNORECASE)
    hits = [(number, match[1].strip()) for number, line in enumerate(lines, 1) if (match := matcher.match(line))]
    if not hits:
        return Field(problem="not found")
    values = {value for _, value in hits}
    if len(values) > 1:
        return Field(line=hits[0][0], problem=f"found {len(values)} different values: {', '.join(sorted(values))}")
    return Field(value=hits[0][1], line=hits[0][0])


def money(lines: list[str], label: str) -> Field:
    field = find(lines, label, MONEY)
    if field.value is not None:
        field.value = to_money(field.value)
    return field


def day(lines: list[str], label: str) -> Field:
    field = find(lines, label)
    if field.value is not None:
        parsed = to_date(field.value)
        if parsed is None:
            field.problem = f"'{field.value}' is not one unambiguous date"
        field.value = parsed
    return field


def first_line(lines: list[str]) -> Field:
    for number, line in enumerate(lines, 1):
        if line.strip():
            return Field(value=line.strip(), line=number)
    return Field(problem="not found")
