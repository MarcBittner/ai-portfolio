"""Reads the made-up clinic's files. Password values are removed before anything else sees them."""
import csv
import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

DATA = Path(__file__).parent / "data"


def at(text: str) -> datetime:
    return datetime.fromisoformat(text)


def scrub(value):
    """A vault export carries the password itself, in the login and in every history entry."""
    if isinstance(value, dict):
        return {k: scrub(v) for k, v in value.items() if k != "password"}
    if isinstance(value, list):
        return [scrub(v) for v in value]
    return value


def read_json(name: str):
    return scrub(json.loads((DATA / name).read_text()))


def read_csv(name: str) -> list[dict]:
    with open(DATA / name, newline="") as f:
        return list(csv.DictReader(f))


def sha256(name: str) -> str:
    return hashlib.sha256((DATA / name).read_bytes()).hexdigest()


def field_of(item: dict, name: str, default=""):
    return next((f["value"] for f in item.get("fields", []) if f["name"] == name), default)


@dataclass
class Files:
    roster: dict
    events: list
    items: list
    reviews: list
    shifts: list = field(default_factory=list)
    clinic: dict = field(default_factory=dict)
    log_start: datetime | None = None

    def __post_init__(self):
        if self.log_start is None and self.events:
            self.log_start = at(min(e["date"] for e in self.events))

    def item(self, item_id: str) -> dict:
        return next(i for i in self.items if i["id"] == item_id)


def load() -> Files:
    return Files(
        roster={r["id"]: r for r in read_csv("roster.csv")},
        events=read_json("vault_events.json")["data"],
        items=read_json("vault_logins.json")["items"],
        reviews=[read_json(f"reviews/{p.name}") for p in sorted((DATA / "reviews").glob("*.json"))],
        shifts=read_csv("shifts.csv"),
        clinic=read_json("clinic.json"),
    )
