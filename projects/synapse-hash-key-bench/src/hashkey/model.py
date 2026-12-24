"""Tables, designs and the errors a reader can cause."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

DISTRIBUTIONS = 60
REPLICATE_LIMIT_GB = 2.0
COLUMNSTORE_ROWS = 60_000_000  # one million rows for each distribution fill a row group


class ReaderError(ValueError):
    """The reader's input is at fault; the text is shown as it is."""


@dataclass(frozen=True)
class Column:
    name: str
    type: str

    @property
    def width(self) -> float:
        """Bytes of one value before compression; text is taken as half full."""
        kind = self.type.split("(")[0].upper()
        if kind in ("VARCHAR", "NVARCHAR"):
            return int(re.search(r"\d+", self.type)[0]) / 2
        if kind == "CHAR":
            return int(re.search(r"\d+", self.type)[0])
        return {"BIT": 1, "DATE": 3, "INT": 4, "BIGINT": 8, "DECIMAL": 9}[kind]

    @property
    def is_text(self) -> bool:
        return "CHAR" in self.type.upper()


@dataclass(frozen=True)
class Table:
    name: str
    columns: tuple[Column, ...]
    key: str | None
    scale: int  # one sample row stands for this many rows in the pool
    loads: int  # loads in a week
    numeric_text: tuple[str, ...] = ()  # text columns that hold a number another table keeps as BIGINT

    def column(self, name: str) -> Column | None:
        return next((c for c in self.columns if c.name == name), None)


@dataclass(frozen=True)
class Design:
    """How a table is spread. `fixed` means its number-in-text columns are rebuilt as BIGINT."""

    kind: str  # HASH, ROUND_ROBIN or REPLICATE
    column: str | None = None
    fixed: bool = False

    def label(self) -> str:
        if self.kind != "HASH":
            return self.kind
        return f"HASH({self.column}{' as BIGINT' if self.fixed else ''})"

    @staticmethod
    def parse(text: str) -> Design:
        m = re.fullmatch(r"HASH\((\w+)( as BIGINT)?\)", text)
        if m:
            return Design("HASH", m[1], bool(m[2]))
        if text in ("ROUND_ROBIN", "REPLICATE"):
            return Design(text)
        raise ReaderError(f"{text!r} is not a distribution. Use HASH(column), ROUND_ROBIN or REPLICATE.")


@dataclass
class Edge:
    """An equality between two tables of one query."""

    left: int
    right: int
    left_column: str
    right_column: str


@dataclass
class Query:
    name: str
    runs: int
    sql: str
    tables: list[str] = field(default_factory=list)
    aliases: list[str] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    outer: dict[int, int] = field(default_factory=dict)  # left-joined table -> tables it needs first, as a bit mask
    used: list[set[str]] = field(default_factory=list)
    filters: list[tuple[int, str]] = field(default_factory=list)  # tables it reads, as a bit mask, and the text
    groups: list[tuple[int, str]] = field(default_factory=list)
    distinct: list[tuple[int, str]] = field(default_factory=list)
    aggregates: bool = False
