"""The ordinary way: each office counts its own list, and the three reports are added together.

Each office reads its own words correctly and takes out its own double entries. What it cannot see
is the other offices' lists, and anyone who is not ready on sailing day is counted as lost.
"""
from dataclasses import dataclass

from .model import SAIL, STEPS, step_at
from .people import fold


@dataclass
class Row:
    office: str
    apps: list
    ready: bool
    step: int  # the step the office's own status says she stopped at


def own_keys(contact, record):
    return [("license", record.register, record.license),
            ("person", contact["Email"].lower(), contact["Birthdate"], fold(contact["FirstName"]))]


class Reports:
    def __init__(self, season, records):
        merged, where = [], {}
        for r in records:
            keys = [(r.office, *k) for k in own_keys(season.contacts[r.contact], r)]
            hit = next((where[k] for k in keys if k in where), None)
            if hit is None:
                hit = len(merged)
                merged.append([])
            merged[hit].append(r)
            where.update(dict.fromkeys(keys, hit))
        self.rows = []
        for group in merged:
            ready = [r for r in group if r.ends[-1] and r.ends[-1] <= SAIL
                     and (not r.gave_up or r.ends[-1] < r.gave_up)]
            kept = ready[0] if ready else max(group, key=lambda r: r.start)
            day = min(kept.gave_up or SAIL, SAIL)
            step = 5 if ready else min(step_at(kept.ends, day), 5)
            self.rows.append(Row(kept.office, [r.app for r in group], bool(ready), step))

    def picture(self):
        out = []
        for number, name in enumerate(STEPS, 1):
            here = [r for r in self.rows if r.ready or r.step >= number]
            lost = sum(not r.ready and r.step == number for r in here)
            out.append({"name": name, "came": len(here), "lost": lost, "went_on": len(here) - lost})
        return out

    def worst_step(self):
        picture = self.picture()
        return 1 + max(range(5), key=lambda k: picture[k]["lost"])

    def could_win(self, change):
        """How many lost applications the added reports show at the step the change touches."""
        step = {"check-first": 3, "one-form": 4, "weeks-first": 5}[change]
        return self.picture()[step - 1]["lost"]

    def ready(self):
        return sum(r.ready for r in self.rows)
