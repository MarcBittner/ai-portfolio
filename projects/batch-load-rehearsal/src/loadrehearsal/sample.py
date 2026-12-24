"""Invented files of an invented eye-drop maker, and the load rules a visitor can pick."""

from functools import cache
from pathlib import Path

HERE = Path(__file__).parent
NIGHTS = ("0522", "0529", "0605")
PREFIX = {
    "orders": "planning",
    "filling": "filling",
    "lab": "lab",
    "coldstore": "coldstore",
    "complaints": "complaints",
}
ARRIVAL = (
    "orders_0612.jsonl",
    "filling_0612.jsonl",
    "lab_0612.csv",
    "lab_0605_resent.csv",
    "coldstore_0612.csv",
    "complaints_0612.jsonl",
)

RULES = {
    key: {"name": name, "about": about, "sql": (HERE / "sql" / f"{key}.sql").read_text()}
    for key, name, about in (
        (
            "last_file_wins",
            "Last file wins",
            "The rule this load runs today. Whatever file arrives last replaces what is stored.",
        ),
        (
            "newest_hard_delete",
            "Newest version wins, deletes remove the row",
            "Compares version numbers, so an old copy cannot replace a newer one.",
        ),
        (
            "newest_with_markers",
            "Newest version wins, deletes leave a marker",
            "As above, and a deleted record keeps its id and version, with the details blanked.",
        ),
        ("append", "Append every row", "No matching at all. Shows what a plain insert does."),
    )
}


def _read(folder: str, name: str) -> dict:
    return {"name": name, "feed": PREFIX[name.split("_")[0]], "text": (HERE / "sample" / folder / name).read_text()}


@cache
def _earlier() -> tuple:
    names = sorted(p.name for p in (HERE / "sample" / "earlier").iterdir())
    order = list(PREFIX)
    return tuple(
        _read("earlier", n)
        for night in NIGHTS
        for n in sorted((x for x in names if night in x), key=lambda x: order.index(x.split("_")[0]))
    )


def earlier() -> list[dict]:
    return [dict(f) for f in _earlier()]


def tonight() -> list[dict]:
    return [_read("tonight", n) for n in ARRIVAL]
