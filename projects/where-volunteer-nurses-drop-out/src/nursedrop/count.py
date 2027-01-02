"""Counts people, not records, from the history of the status field."""
from collections import Counter
from dataclasses import dataclass
from statistics import median

from . import people, replay, report, words
from .load import day
from .model import READY, SAIL, STEPS, Record, silent, step_at

__all__ = ["Record", "count"]

# Minutes of staff time per extra item. Assumed, and said so on the page.
MINUTES = {"check-first": 15, "one-form": 20, "weeks-first": 5}


@dataclass
class LeftOut:
    app: str
    office: str
    reason: str
    word: str = ""


@dataclass
class Person:
    apps: list
    contacts: list
    step: int
    outcome: str
    counted: Record


def read(application, changes, contact_id):
    office = application["Office__c"]
    ends, gave_up, later = [None] * 5, None, False
    # Only the last word of a day stands: a clerk's slip set right the same day is no change.
    last_of_day = {}
    for h in changes:
        last_of_day[day(h["CreatedDate"])] = h["NewValue"]
    for when, word in sorted(last_of_day.items()):
        if word == words.GAVE_UP[office]:
            gave_up = gave_up or when
        elif word == words.LATER[office]:
            later = True
        else:
            for k in range(words.DONE[office][word]):
                ends[k] = ends[k] or when
    return Record(application["Id"], contact_id, office, day(application["CreatedDate"]), ends, gave_up, later,
                  day(application["Last_Heard_From__c"]), application["License_Register__c"],
                  application["License_Number__c"])


def place(record, change="nothing", middle=None):
    """(step, outcome, ready day) of one application on sailing day."""
    ready = replay.ready(record, change, middle)
    if ready:
        return 5, "ready", ready
    ends = replay.moved(record, change, middle)
    if record.gave_up and record.gave_up <= SAIL:
        return min(step_at(ends, record.gave_up), 5), "gave_up", None
    step = min(step_at(ends, SAIL), 5)
    return step, "silent" if silent(record) else "waiting", None


def choose(records, placed):
    """Which of one nurse's applications counts: a ready one; else her last open try; else her last try."""
    def rank(r):
        step, outcome, ready = placed[r.app]
        if outcome == "ready":
            return 2, -ready.toordinal(), 0
        if outcome != "gave_up":
            return 1, step, r.start.toordinal()
        return 0, r.start.toordinal(), step

    return max(records, key=rank)


class Result:
    def __init__(self, season, records, left_out, everything=False):
        self.season, self.records, self.left_out = season, records, left_out
        groups, self.pairs = people.link(season.contacts, records, season.confirmed, everything)
        by_contact = {r.contact: r for r in records}
        self.groups = [sorted((by_contact[c] for c in g), key=lambda r: r.app) for g in groups]
        self.groups.sort(key=lambda g: g[0].app)
        self.middle = self._middle()
        self.people = [self._person(g, "nothing")[0] for g in self.groups]
        self.reports = report.Reports(season, records)

    def _middle(self):
        """The middle value of the finished lengths of each step, per office."""
        out = {}
        for office in words.OFFICES:
            finished = [replay.lengths(r) for r in self.records if r.office == office]
            out[office] = [round(median([x[k] for x in finished if x[k] is not None] or [0])) for k in range(5)]
        return out

    def _person(self, group, change, upto=False):
        placed = {r.app: place(r, change, self.middle[r.office] if upto else None) for r in group}
        counted = choose(group, placed)
        step, outcome, _ = placed[counted.app]
        return Person([r.app for r in group], [r.contact for r in group], step, outcome, counted), counted

    def ready_people(self, change, upto=False):
        """Index of each nurse who is ready in time, with the office that got her there."""
        out = {}
        for i, group in enumerate(self.groups):
            person, counted = self._person(group, change, upto)
            if person.outcome == "ready":
                out[i] = counted.office
        return out

    def ready_numbers(self, change):
        return len(self.ready_people(change)), len(self.ready_people(change, upto=True))

    def gain_by_office(self, change):
        before = self.ready_people("nothing")
        new = Counter(office for i, office in self.ready_people(change).items() if i not in before)
        return {office: new[office] for office in words.OFFICES}

    def picture(self, change="nothing"):
        persons = [self._person(g, change)[0] for g in self.groups]
        out = []
        for number, name in enumerate(STEPS, 1):
            here = [p for p in persons if p.outcome == "ready" or p.step >= number]
            box = {"name": name, "came": len(here), "gave_up": 0, "waiting": 0, "silent": 0}
            for p in here:
                if p.outcome != "ready" and p.step == number:
                    box[p.outcome] += 1
            box["went_on"] = box["came"] - box["gave_up"] - box["waiting"] - box["silent"]
            out.append(box)
        return out

    def worst_step(self):
        picture = self.picture()
        return 1 + max(range(5), key=lambda k: picture[k]["gave_up"])

    def price(self, change):
        """Extra work the change causes, counted on last season's nurses."""
        extra = 0
        for p in self.people:
            step = READY if p.outcome == "ready" else p.step
            if change == "check-first":
                extra += step <= 2  # never reached the check, would now be checked
            elif change == "one-form":
                extra += step == 3 and p.counted.office != "NL"  # asked before the check is through
            elif change == "weeks-first":
                extra += step <= 4  # asked for weeks long before it matters
        return {"count": extra, "hours": round(extra * MINUTES[change] / 60), "minutes": MINUTES[change]}


def count(season, everything=False):
    records, left_out = [], []
    for a in season.applications:
        office, changes = a["Office__c"], season.history.get(a["Id"], [])
        unknown = [w for h in changes for w in (h["OldValue"], h["NewValue"]) if not words.known(office, w)]
        if a["Profession__c"] != "Nurse":
            left_out.append(LeftOut(a["Id"], office, "not a nurse", a["Profession__c"]))
        elif unknown:
            left_out.append(LeftOut(a["Id"], office, "unknown status", unknown[0]))
        else:
            records.append(read(a, changes, a["Contact__c"]))
    return Result(season, records, left_out, everything)

