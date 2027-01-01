"""One blood pressure record as it arrived from one source."""

from dataclasses import dataclass

SOURCES = {"practice": "the practice's own visit", "outside": "the outside specialist's record", "home": "the home cuff"}


@dataclass(frozen=True)
class Record:
    source: str
    number: str  # the record's number in its own system
    taken: str  # FHIR dateTime: with an offset, or a day only
    systolic: float
    diastolic: float
    unit: str = "mm[Hg]"
    version: int = 1
    status: str = "final"
    setting: str = "visit"  # visit, emergency or home
