"""Reads the three files each office exports: contacts, applications and the history of the status field."""

import csv
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

OFFICES = ("us", "uk", "nl")
BIRTHDATE = {"us": "%m/%d/%Y", "uk": "%d/%m/%Y", "nl": "%d-%m-%Y"}


@dataclass
class Record:
    """One application. It is read and linked for the count, and never changed."""

    id: str
    office: str
    first: str
    last: str
    born: date
    email: str
    phone: str
    country: str
    role: str
    register: str
    number: str
    created: date
    history: list  # (day, status word), oldest first
    heard: date | None


def _rows(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load(folder: Path) -> tuple[list[Record], list[tuple]]:
    records = []
    for office in OFFICES:
        contacts = {r["Id"]: r for r in _rows(folder / f"{office}_Contact.csv")}
        lines: dict[str, list] = {}
        history = _rows(folder / f"{office}_Application__History.csv")
        for r in sorted(history, key=lambda r: r["CreatedDate"]):
            if r["Field"] == "Status__c":
                lines.setdefault(r["ParentId"], []).append((date.fromisoformat(r["CreatedDate"][:10]), r["NewValue"]))
        for a in _rows(folder / f"{office}_Application__c.csv"):
            c = contacts[a["Contact__c"]]
            records.append(Record(
                id=a["Id"], office=office, first=c["FirstName"], last=c["LastName"],
                born=datetime.strptime(c["Birthdate"], BIRTHDATE[office]).date(), email=c["Email"], phone=c["Phone"],
                country=c["MailingCountry"], role=a["Role__c"], register=a["License_Register__c"],
                number=a["License_Number__c"], created=date.fromisoformat(a["CreatedDate"][:10]),
                history=lines.get(a["Id"], []),
                heard=date.fromisoformat(a["Last_Heard_From__c"]) if a["Last_Heard_From__c"] else None))
    confirmed = [(r["ApplicationA"], r["ApplicationB"], r["By"], r["Date"]) for r in _rows(folder / "confirmed.csv")]
    return records, confirmed
