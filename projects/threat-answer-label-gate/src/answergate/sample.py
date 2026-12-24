import json
from pathlib import Path

from .sources import Pack, build

_DIR = Path(__file__).parent / "data"
DOCS: list[dict] = json.loads((_DIR / "sources.json").read_text(encoding="utf-8"))
CASES: list[dict] = json.loads((_DIR / "cases.json").read_text(encoding="utf-8"))


def pack(docs: list[dict] | None = None) -> Pack:
    return build(DOCS if docs is None else docs)


NEWEST = pack().newest
