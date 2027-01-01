"""The records and the changes that stand on them. Undo removes one change, not everything after it."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Change:
    id: str
    company: str
    field: str
    after: str
    rests_on: tuple = ()  # (company, field, value) facts the change was made on


def replay(base: dict, changes: list) -> dict:
    records = {company: dict(values) for company, values in base.items()}
    for change in changes:
        records[change.company][change.field] = change.after
    return records


class Ledger:
    def __init__(self, base: dict):
        self.base = replay(base, [])
        self.records = replay(base, [])
        self.standing: list[Change] = []
        self.before: dict[str, str] = {}  # change id -> the value it replaced

    def apply(self, change: Change) -> None:
        self.before[change.id] = self.records[change.company][change.field]
        self.records[change.company][change.field] = change.after
        self.standing.append(change)

    def _find(self, change_id: str) -> int:
        return next(i for i, c in enumerate(self.standing) if c.id == change_id)

    def later_same_field(self, change_id: str) -> list[str]:
        start = self._find(change_id)
        this = self.standing[start]
        return [c.id for c in self.standing[start + 1 :] if (c.company, c.field) == (this.company, this.field)]

    def dependents(self, removed: set) -> list[str]:
        """Standing changes that would lose a fact they rest on if `removed` were taken back."""
        gone = set(removed)
        found = []
        while True:
            left = replay(self.base, [c for c in self.standing if c.id not in gone])
            new = [
                c.id
                for c in self.standing
                if c.id not in gone
                and any(self.records[co][f] == v and left[co][f] != v for co, f, v in c.rests_on)
            ]
            if not new:
                return [c.id for c in self.standing if c.id in found]
            found += new
            gone |= set(new)

    def undo(self, ids: set) -> None:
        for change_id in [c.id for c in reversed(self.standing) if c.id in ids]:
            later = self.later_same_field(change_id)
            change = self.standing.pop(self._find(change_id))
            previous = self.before.pop(change_id)
            if later:
                self.before[later[0]] = previous
            else:
                self.records[change.company][change.field] = previous
