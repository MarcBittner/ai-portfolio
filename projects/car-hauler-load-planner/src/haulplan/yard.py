"""The yard of one day, and what the planner needs to know about its cars."""

import json
from datetime import date

from .search import DATA

KINDS = json.loads((DATA / "kinds.json").read_text())


def load(name):
    return json.loads((DATA / name).read_text())


def with_car(yard, car):
    return {**yard, "cars": [*yard["cars"], car]} if car else yard


def sendable(yard):
    """Cars that may leave today: not on hold, and the dealer takes delivery."""
    return [c for c in yard["cars"] if not c.get("hold") and yard["dealers"][c["dealer"]]["open"]]


def direction(yard, car):
    return yard["dealers"][car["dealer"]]["direction"]


def for_search(yard, cars):
    """Cars as the search wants them: measures, and the stop number by distance."""
    dealers = sorted({c["dealer"] for c in cars}, key=lambda d: yard["dealers"][d]["miles"])
    return [{"id": c["id"], "stop": dealers.index(c["dealer"]), **KINDS[c["kind"]]} for c in cars]


def late_days(yard, car):
    """Days past the promise if this car first leaves tomorrow."""
    return max(0, (date.fromisoformat(yard["date"]) - date.fromisoformat(car["promised"])).days + 1)
