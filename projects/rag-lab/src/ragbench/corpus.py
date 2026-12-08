from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).parent / "data"


@dataclass(frozen=True)
class Doc:
    id: str
    title: str
    text: str


@dataclass(frozen=True)
class Query:
    id: str
    text: str
    gold: tuple[str, ...]
    answer: str


def _rows(name: str) -> list[list[str]]:
    out = []
    for line in (DATA / name).read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            out.append(line.split("|"))
    return out


@lru_cache(maxsize=1)
def docs() -> tuple[Doc, ...]:
    return tuple(Doc(r[0], r[1], "|".join(r[2:])) for r in _rows("corpus.txt"))


@lru_cache(maxsize=1)
def queries() -> tuple[Query, ...]:
    ds = {d.id for d in docs()}
    out = []
    for r in _rows("queries.txt"):
        gold = tuple(g for g in r[2].split(",") if g)
        if not gold or not set(gold) <= ds:
            raise ValueError(f"query {r[0]} has unknown gold ids")
        out.append(Query(r[0], r[1], gold, "|".join(r[3:])))
    return tuple(out)


def doc_by_id() -> dict[str, Doc]:
    return {d.id: d for d in docs()}
