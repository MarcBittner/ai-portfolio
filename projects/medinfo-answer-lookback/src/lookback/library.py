"""The approved responses and which version is in force in a country on a day."""
import json
from pathlib import Path

DATA = Path(__file__).parent / "data"
_approved = json.loads((DATA / "approved.json").read_text(encoding="utf8"))
_log = json.loads((DATA / "log.json").read_text(encoding="utf8"))

PRODUCT: str = _approved["product"]
SUBSTANCE: str = _approved["substance"]
DOCUMENTS: list[dict] = _approved["documents"]
CONVERSATIONS: list[dict] = _log["conversations"]
DESK_TIME: str = _log["desk_time"]
COUNTRIES = {"US": "United States", "DE": "Germany", "CA": "Canada"}


def in_country(country: str) -> str:
    return "the United States" if country == "US" else COUNTRIES[country]


def label(doc: dict) -> str:
    return f"{doc['id']} v{doc['version']}"


def by_label(name: str) -> dict:
    return next(d for d in DOCUMENTS if label(d) == name)


def is_in_force(doc: dict, country: str, day: str) -> bool:
    span = doc["in_force"].get(country)
    return bool(span) and span[0] <= day[:10] and (span[1] is None or day[:10] <= span[1])


def in_force(country: str, day: str) -> list[dict]:
    return [d for d in DOCUMENTS if is_in_force(d, country, day)]
