"""The invented month. Files, so that a reader can open them and copy the format."""
from functools import cache
from pathlib import Path

from .records import Case, Event, parse_cases, parse_events

FILES = Path(__file__).parent / "sample"


@cache
def text(name: str) -> str:
    return (FILES / name).read_text()


def records() -> tuple[dict[str, Case], list[Event]]:
    cases = parse_cases(text("cases.csv"))
    return cases, parse_events(text("events.csv"), set(cases))
