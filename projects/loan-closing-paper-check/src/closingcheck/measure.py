"""How often the check misses a real fault or asks a needless question, per kind of fault."""

from datetime import date
from functools import cache

from . import folder as papers
from . import folders, history, reading, rules, schedule

KINDS = {
    "absent": "Paper not in the folder",
    "unsigned": "Signature line blank",
    "name": "Wrong holder's name",
    "grid": "Grid connection too small",
    "dates": "Completion after the delivery date",
    "insurance": "Lender not on the insurance",
    "stale": "Paper too old at closing",
    "other": "Other figures that seem to disagree",
}
KIND_OF = {"term": "other", "amount": "other", "acres": "other", "energy": "other"}


def kind_of(key):
    prefix = key.split(":")[0]
    return KIND_OF.get(prefix, prefix)


def presence_only(folder):
    return {f"absent:{kind}" for kind in rules.REQUIRED if kind not in folder.papers}


@cache
def report(seed=folders.PAGE_SEED, count=folders.COUNT):
    past = history.deals()
    rows = {k: {"name": name, "faults": 0, "missed": 0, "told": 0, "needless": 0, "presence_missed": 0}
            for k, name in KINDS.items()}
    presence_needless = 0
    for folder, truth in folders.make(seed, count):
        out = schedule.work_out(folder, reading.PatternReader().read(folder), "B", past, date(2027, 1, 4))
        found = {i.key for i in out.result.items}
        listed = presence_only(folder)
        for key in truth:
            row = rows[kind_of(key)]
            row["faults"] += 1
            row["missed"] += key not in found
            row["presence_missed"] += key not in listed
            if key not in found:
                name = papers.NAMES[key.split(":")[1]]
                row["told"] += any(u.text.startswith(name) for u in out.result.unread)
        for key in found - truth:
            rows[kind_of(key)]["needless"] += 1
        presence_needless += len(listed - truth)
    return {"folders": count, "rows": list(rows.values()), "presence_needless": presence_needless}
