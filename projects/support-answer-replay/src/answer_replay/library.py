"""Loads map files and answers from disk, and the sample data that ships with the tool."""
from pathlib import Path

from pydantic import ValidationError

from .answers import parse_many
from .models import Answer, AppMap

DATA = Path(__file__).parent / "data"
SAMPLE_BUILDS = ("8.3.0", "8.4.0", "8.4.1")


class BadMap(ValueError):
    pass


def read_map(text: str | bytes, name: str = "map") -> AppMap:
    try:
        return AppMap.model_validate_json(text)
    except ValidationError as e:
        lines = [f"{'.'.join(map(str, x['loc'])) or 'file'}: {x['msg'].removeprefix('Value error, ')}"
                 for x in e.errors()[:5]]
        raise BadMap(f"{name} is not a usable map. " + "; ".join(lines)) from e


def sample_map(build: str) -> AppMap:
    return read_map((DATA / "maps" / f"{build}.json").read_bytes(), build)


def sample_answers() -> list[Answer]:
    found, problems = read_answers(DATA / "answers")
    assert not problems, problems
    return found


def read_answers(folder: Path) -> tuple[list[Answer], list[str]]:
    files = sorted(folder.rglob("*.md")) if folder.is_dir() else [folder]
    return parse_many({str(f.name): f.read_text(encoding="utf-8", errors="replace") for f in files})
