"""Whose account is it? Number, then work address, then an address HR holds. A name alone never decides."""

from dataclasses import dataclass
from datetime import date

QUARTER = (date(2026, 10, 1), date(2026, 12, 31))


@dataclass
class Person:
    rows: list[dict]

    @property
    def latest(self) -> dict:
        return max(self.rows, key=lambda r: r["start_date"])

    @property
    def name(self) -> str:
        return f"{self.latest['first_name']} {self.latest['last_name']}"

    @property
    def office(self) -> str:
        return self.latest["office"]

    @property
    def leaver(self) -> bool:
        last = self.latest["last_day"]
        return bool(last) and all(r["last_day"] for r in self.rows) and QUARTER[0] <= last <= QUARTER[1]


def _words(name: str) -> str:
    return " ".join(name.lower().replace(".", " ").split())


def _addresses(row: dict, column: str) -> list[str]:
    return [a.strip().lower() for a in row[column].split(";") if a.strip()]


class Directory:
    """The HR file, with rows that share a private address read as one person."""

    def __init__(self, rows: list[dict], shared: set[str]):
        self.shared = shared
        grouped: dict[str, list[dict]] = {}
        for row in rows:
            grouped.setdefault(row["personal_email"].lower() or row["employee_number"], []).append(row)
        self.people = [Person(r) for r in grouped.values()]
        self.numbers: dict[str, Person] = {}
        self.work: dict[str, dict[int, tuple[Person, str]]] = {}
        self.personal: dict[str, Person] = {}
        self.names: dict[str, list[Person]] = {}
        for person in self.people:
            names = {_words(person.name)}
            for row in person.rows:
                self.numbers[row["employee_number"]] = person
                if row["personal_email"]:
                    self.personal[row["personal_email"].lower()] = person
                for column, rule in (("work_email", "work address"), ("former_work_emails", "former work address"),
                                     ("other_work_emails", "work address")):
                    for address in _addresses(row, column):
                        self.work.setdefault(address, {}).setdefault(id(person), (person, rule))
                for address in _addresses(row, "former_work_emails"):
                    names.add(_words(address.split("@")[0]))
            for name in names:
                self.names.setdefault(name, []).append(person)

    def match(self, account: dict) -> tuple[str, list[Person]]:
        """(rule, people). The rule "ask" means a person must decide between or confirm the people."""
        email = account["email"]
        if email in self.shared:
            return "shared mailbox", []
        if account["number"] in self.numbers:
            return "employee number", [self.numbers[account["number"]]]
        holders = self.work.get(email, {})
        if len(holders) > 1 and account["closed_at"]:
            # An account closed before the successor started was the former holder's.
            before = {k: v for k, v in holders.items()
                      if min(r["start_date"] for r in v[0].rows) <= account["closed_at"].date()}
            holders = before or holders
        if len(holders) == 1:
            person, rule = next(iter(holders.values()))
            return rule, [person]
        if holders:
            return "ask: one address, two people", [person for person, _ in holders.values()]
        if email in self.personal:
            return "address HR holds", [self.personal[email]]
        named = self.names.get(_words(account["name"]), [])
        return ("ask: name only", named) if named else ("no match", [])
