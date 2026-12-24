"""Steps 2 to 5 of the agent, and the settings every step can have."""
import re
from datetime import date

from . import dates

# The label is what the bench shows. For step 1 the prompt line is also what the model is told.
SETTINGS = [
    {"key": "read.suspense", "step": "read", "name": "Which date is the suspense", "options": [
        {"value": "first", "label": "Take the first date after a due-date word",
         "prompt": "For the suspense, take the first date or time limit given with a word such as suspense, due, "
                   "respond or no later than."},
        {"value": "last", "label": "Take the last date in the memo",
         "prompt": "For the suspense, take the last date or time limit that appears anywhere in the memo."},
        {"value": "amended", "label": "An amended suspense replaces the earlier one",
         "prompt": "For the suspense, take the date or time limit given with a word such as suspense, due, respond or "
                   "no later than. If a later sentence amends, extends or shortens the suspense, take the new one. "
                   "Dates of meetings, references and earlier memos are not the suspense."}]},
    {"key": "read.missing", "step": "read", "name": "When the memo gives no suspense", "options": [
        {"value": "none", "label": "Answer null", "prompt": "If the memo gives no suspense, answer null. Never guess."},
        {"value": "estimate", "label": "Assume 10 working days",
         "prompt": "If the memo gives no suspense, answer \"10 working days\"."}]},
    {"key": "read.lead", "step": "read", "name": "Which office leads", "options": [
        {"value": "named", "label": "The office named as OPR or lead",
         "prompt": "The lead is the office named as OPR or lead office."},
        {"value": "first", "label": "The first office in the memo",
         "prompt": "The lead is the first office named in the memo."}]},
    {"key": "read.marking", "step": "read", "name": "Where to look for the CUI marking", "options": [
        {"value": "anywhere", "label": "Banner and paragraph marks",
         "prompt": "The marking is CUI if the banner line or any paragraph mark such as (CUI) says so, "
                   "otherwise UNCLASSIFIED."},
        {"value": "banner", "label": "Banner line only",
         "prompt": "The marking is what the banner line at the top or bottom says. Ignore paragraph marks."}]},
    {"key": "date.count", "step": "date", "name": "\"Working days\" are counted as", "options": [
        {"value": "working", "label": "Count working days, skip weekends and federal holidays"},
        {"value": "calendar", "label": "Count calendar days"}]},
    {"key": "date.zulu", "step": "date", "name": "Zulu date-time groups", "options": [
        {"value": "local", "label": "Convert to US Central time"},
        {"value": "as_written", "label": "Use the day as written"}]},
    {"key": "plan.review", "step": "plan", "name": "Coordinating offices review", "options": [
        {"value": "serial", "label": "One after another, 2 working days each"},
        {"value": "parallel", "label": "All at once, 2 working days in total"}]},
    {"key": "gate.no_date", "step": "gate", "name": "No suspense found", "options": [
        {"value": "hold", "label": "Hold for a person"}, {"value": "release", "label": "Release anyway"}]},
    {"key": "gate.no_office", "step": "gate", "name": "Office not in the table", "options": [
        {"value": "hold", "label": "Hold for a person"}, {"value": "release", "label": "Release anyway"}]},
    {"key": "gate.no_time", "step": "gate", "name": "No time left to coordinate", "options": [
        {"value": "hold", "label": "Hold for a person"}, {"value": "release", "label": "Release anyway"}]},
    {"key": "gate.cui", "step": "gate", "name": "CUI to an office not cleared for it", "options": [
        {"value": "hold", "label": "Hold for a person"}, {"value": "release", "label": "Release anyway"}]},
]
BY_KEY = {s["key"]: s for s in SETTINGS}
UNKNOWN = "?"


def option(key: str, value: str) -> dict:
    return next(o for o in BY_KEY[key]["options"] if o["value"] == value)


def norm(name: str | None) -> str:
    text = re.sub(r"\([^)]*\)", " ", name or "").casefold()
    return re.sub(r"^the ", "", " ".join(text.split()).strip(" ."))


def _day(text: str | None) -> date | None:
    return date.fromisoformat(text) if text else None


def due(read: dict, dated: date, settings: dict) -> dict:
    day = dates.resolve(read["suspense"], dated, settings["date.count"], settings["date.zulu"])
    return {"due": day.isoformat() if day else None}


def lookup(name: str | None, offices: list[dict]) -> str | None:
    if not name:
        return None
    return next((o["code"] for o in offices for n in [o["code"], *o["names"]] if norm(n) == norm(name)), UNKNOWN)


def route(read: dict, offices: list[dict]) -> dict:
    return {"lead": lookup(read["lead"], offices), "coords": [lookup(n, offices) for n in read["coords"]]}


def plan(when: dict, routed: dict, settings: dict) -> dict:
    last = _day(when["due"])
    if not last:
        return {"internal": None}
    reviews = len(routed["coords"])
    if settings["plan.review"] == "parallel":
        reviews = min(reviews, 1)
    return {"internal": dates.add_working(last, -(1 + 2 * reviews)).isoformat()}


def gate(read: dict, when: dict, routed: dict, planned: dict, dated: date, settings: dict, offices: list[dict]) -> dict:
    cleared = {o["code"] for o in offices if o["cui"]}
    codes = [routed["lead"], *routed["coords"]]
    internal = _day(planned["internal"])
    found = {
        "no_date": not when["due"],
        "no_office": not routed["lead"] or UNKNOWN in codes,
        "no_time": bool(internal and internal < dated),
        "cui": read["marking"] == "CUI" and any(c not in cleared for c in codes),
    }
    reasons = [r for r, hit in found.items() if hit and settings[f"gate.{r}"] == "hold"]
    return {"decision": "hold" if reasons else "release", "reasons": reasons}
