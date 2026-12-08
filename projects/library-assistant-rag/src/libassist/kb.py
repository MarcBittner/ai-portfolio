"""Knowledge base, labelled cases and the fine policy table."""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).parent / "data"

# Per day, cap. Mirrored in kb.txt d04; tests assert the two agree.
FINE_POLICY = {
    "book": (0.25, 10.00),
    "magazine": (0.25, 10.00),
    "dvd": (1.00, 15.00),
    "laptop": (5.00, 50.00),
}


@dataclass(frozen=True)
class Doc:
    id: str
    category: str
    title: str
    text: str


@dataclass(frozen=True)
class Case:
    id: str
    klass: str
    question: str
    gold: tuple[str, ...]
    facts: tuple[str, ...]


def _rows(name: str) -> list[list[str]]:
    out = []
    for line in (DATA / name).read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            out.append(line.split("|"))
    return out


@lru_cache
def docs() -> tuple[Doc, ...]:
    return tuple(Doc(*r) for r in _rows("kb.txt"))


@lru_cache
def cases() -> tuple[Case, ...]:
    return tuple(
        Case(r[0], r[1], r[2], tuple(x for x in r[3].split(",") if x),
             tuple(x for x in r[4].split(",") if x))
        for r in _rows("cases.txt"))


def doc_by_id(doc_id: str) -> Doc | None:
    return next((d for d in docs() if d.id == doc_id), None)
