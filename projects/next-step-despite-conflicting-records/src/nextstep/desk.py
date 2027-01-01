"""The six shown firms, asked one at a time."""

from __future__ import annotations

from .engine import Book
from .view import Firm, day, proposal, record, system_lines

SHOWN = ("Halvern Castings", "Corbel Bottling", "Tessary Foods", "Ostrander Gear Works", "Lindqvist Packaging",
         "Marrow Plastics")
NEW_ENTRY_AT = "2026-12-14T09:00:00Z"
NEW_ENTRY_DAY = "2027-01-11"


class Desk:
    def __init__(self, book: Book | None = None):
        self.book = book or Book()
        ids = {a["Name"]: a["Id"] for a in self.book.data["salesforce"]["Account"]}
        self.firm_names = [n for n in SHOWN if n in ids]
        self.firms = {n: Firm(self.book.data, ids[n]) for n in self.firm_names}

    def _contact_of(self, name: str, setting: str) -> str:
        """Whoever the chosen setting believes decides is the one who writes in."""
        firm = self.firms[name]
        claims = self.book.claims(setting, firm.id)
        believed = next((c["value"] for c in claims if c["fact"] == "contact" and c["rank"] == 1), None)
        return believed or next(c["Id"] for c in self.book.data["salesforce"]["Contact"] if c["AccountId"] == firm.id)

    def new_entry_text(self, name: str, setting: str) -> str:
        person = self.firms[name].people[self._contact_of(name, setting)]
        return f"{person} filled in a web form today: come back on {day(NEW_ENTRY_DAY)}."

    def claims(self, name: str, setting: str, new_entry: bool = False) -> list[dict]:
        extra = None
        if new_entry:
            writer = self._contact_of(name, setting)
            extra = {"hs_history": [{"contact_id": writer, "hs_id": "new", "property": "follow_up_on",
                                     "value": NEW_ENTRY_DAY, "ts": NEW_ENTRY_AT, "sourceType": "FORM",
                                     "list_date": None, "current": True}]}
        return self.book.claims(setting, self.firms[name].id, extra)

    def propose(self, name: str, setting: str, new_entry: bool = False) -> dict:
        return proposal(self.firms[name], self.claims(name, setting, new_entry), setting)

    def records(self, name: str, setting: str, new_entry: bool = False) -> list[dict]:
        return [record(self.firms[name], c) for c in self.claims(name, setting, new_entry)]

    def lines(self, name: str) -> list[dict]:
        return system_lines(self.firms[name], self.claims(name, "proven"))
