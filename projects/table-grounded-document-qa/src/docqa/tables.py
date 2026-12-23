"""Lines plus roles become tables: column paths from stacked headers, rows joined across pages, units from captions."""

import re
from dataclasses import dataclass, field

from .layout import NUMBER, Cell, Line


@dataclass
class Value:
    cell: Cell
    page: int
    number: float


@dataclass
class Row:
    label: str
    label_cell: Cell
    page: int
    total: bool
    values: dict[int, Value] = field(default_factory=dict)


@dataclass
class Table:
    title: str
    columns: list[str]
    edges: list[float]
    scale: int = 1
    units: str = ""
    rows: list[Row] = field(default_factory=list)
    pages: list[int] = field(default_factory=list)


@dataclass
class Parsed:
    tables: list[Table]
    notes: list[tuple[int, str]]
    prose: list[Line]


def to_number(text: str) -> float | None:
    if not NUMBER.match(text):
        return None
    negative = text.startswith("(") and text.endswith(")")
    value = float(re.sub(r"[^\d.\-]", "", text))
    return -value if negative else value


def _columns(header: list[Line], edges: list[float]) -> list[str]:
    paths: list[list[str]] = [[] for _ in edges]
    for depth, line in enumerate(header):
        cells = [c for c in line.cells if not edges or c.x1 > edges[0] - 70]
        if depth < len(header) - 1 and cells:
            # A spanning header covers the columns nearest to it.
            centres = [(c.x0 + c.x1) / 2 for c in cells]
            for i, edge in enumerate(edges):
                nearest = min(range(len(cells)), key=lambda k: abs(centres[k] - (edge - 20)))
                paths[i].append(cells[nearest].text)
        else:
            for c in cells:
                i = min(range(len(edges)), key=lambda i: abs(edges[i] - c.x1))
                if abs(edges[i] - c.x1) < 30:
                    paths[i].append(c.text)
    return [" ".join(p) or f"column {i + 1}" for i, p in enumerate(paths)]


def build(lines: list[Line], roles: list[str]) -> Parsed:
    tables: list[Table] = []
    notes: list[tuple[int, str]] = []
    prose: list[Line] = []
    header: list[Line] = []
    current: Table | None = None
    title, units, scale = "", "", 1
    for line, role in zip(lines, roles):
        if role == "header":
            header.append(line)
            continue
        if role in ("data", "total"):
            label = line.cells[0]
            numbers = [(c, to_number(c.text)) for c in line.cells[1:]]
            numbers = [(c, n) for c, n in numbers if n is not None]
            if not numbers or to_number(label.text) is not None:
                prose.append(line)
                continue
            if header:
                edges = [c.x1 for c, _ in numbers]
                columns = _columns(header, edges)
                if current is None or current.columns != columns or current.title != title:
                    current = Table(title, columns, edges, scale, units)
                    tables.append(current)
                header = []
            elif current is None:
                current = Table(title, [f"column {i + 1}" for i in range(len(numbers))], [c.x1 for c, _ in numbers], scale, units)
                tables.append(current)
            row = Row(label.text.rstrip(" *"), label, line.page, role == "total")
            for c, n in numbers:
                i = min(range(len(current.edges)), key=lambda i: abs(current.edges[i] - c.x1))
                if abs(current.edges[i] - c.x1) < 30:
                    row.values[i] = Value(c, line.page, n)
            if label.text.endswith("*"):
                row.label += " *"
            current.rows.append(row)
            if line.page not in current.pages:
                current.pages.append(line.page)
            continue
        header = []
        text = line.text
        if role == "heading":
            title, units, scale, current = text, "", 1, None
        elif role == "note":
            if re.search(r"\bin thousands\b", text, re.IGNORECASE):
                units, scale = text, 1000
            elif text.startswith("*"):
                notes.append((line.page, text))
        else:
            prose.append(line)
    return Parsed(tables, notes, prose)
