"""An invented health system: six clinics, their rule sheet, and one shadow week of calls."""
from datetime import date
from pathlib import Path

from .replay import Settings, Week, read_week

DATA = Path(__file__).parent / "data"
RULES, WORDS, CALLS, PHRASES = ((DATA / f).read_text() for f in ("rules.csv", "words.csv", "calls.csv", "phrases.txt"))
SETTINGS = Settings(today=date(2027, 3, 9), go_live=date(2027, 3, 15))


def sample_week() -> Week:
    return read_week(RULES, WORDS, CALLS, PHRASES.splitlines())
