"""The three prepared month ends and the recorded answers that go with them."""

import json
from pathlib import Path

from .book import Month
from .book import month as read_month

DATA = Path(__file__).parent / "data"
KEYS = ("heronsgate", "quillbrook", "tamarack")


def load(folder: Path) -> Month:
    meta = json.loads((folder / "month.json").read_text())
    return read_month(meta, (folder / "bank.csv").read_text(), (folder / "books.csv").read_text())


def month(key: str) -> Month:
    if key not in KEYS:
        raise KeyError(key)
    return load(DATA / "funds" / key)


def answer(key: str, answers: Path = DATA / "answers") -> dict | None:
    path = answers / f"{key}.json"
    return json.loads(path.read_text()) if path.exists() else None
