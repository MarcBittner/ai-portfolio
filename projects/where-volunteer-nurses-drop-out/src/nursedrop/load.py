"""Reads the export files. Each office's contact list writes the birth date in its own order."""
import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path


@dataclass
class Season:
    contacts: dict
    applications: list
    history: dict
    confirmed: list


def rows(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def birthdate(text, country):
    order = "%m/%d/%Y" if country == "United States" else "%d/%m/%Y"
    return datetime.strptime(text, order).date()


def day(text):
    return date.fromisoformat(text[:10])


def season(folder):
    folder = Path(folder)
    contacts = {}
    for c in rows(folder / "contacts.csv"):
        contacts[c["Id"]] = dict(c, Birthdate=birthdate(c["Birthdate"], c["MailingCountry"]))
    history = defaultdict(list)
    for h in rows(folder / "history.csv"):
        if h["Field"] == "Status__c":
            history[h["ParentId"]].append(h)
    for changes in history.values():
        changes.sort(key=lambda h: h["CreatedDate"])
    return Season(contacts, rows(folder / "applications.csv"), history, rows(folder / "confirmed.csv"))
