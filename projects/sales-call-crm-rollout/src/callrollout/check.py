"""Code that checks an answer before it counts. A stopped answer becomes an empty one and goes to the rep."""
import re
from datetime import date

from . import rules


def clean(field: str, value: str) -> str:
    value = " ".join(str(value).split())
    if field == "fleet_size":
        return value.replace(",", "")
    if field in ("current_provider", "main_need"):
        known = rules.PROVIDERS if field == "current_provider" else list(rules.NEEDS)
        return next((k for k in known if k.lower() == value.lower()), value)
    return value


def squash(text: str) -> str:
    return " ".join(text.replace("\u2019", "'").split()).lower()


def problem(field: str, value: str, quote: str | None, text: str, day: date) -> str:
    """Why the value may not be used, or "". A quote of None means the run carries no quotes at all."""
    if field == "fleet_size" and not re.fullmatch(r"[1-9]\d{0,5}", value):
        return "not a whole number of vehicles"
    if field == "current_provider" and value not in rules.PROVIDERS:
        return "not on the list of providers"
    if field == "main_need" and value not in rules.NEEDS:
        return "not on the list of needs"
    if field == "contract_end" and not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", value):
        return "not a month written as 2027-03"
    if field == "next_meeting":
        try:
            if not re.fullmatch(r"\d{4}-\d\d-\d\d", value) or not rules.within(day, value):
                return "not a day within a year after the call"
        except ValueError:
            return "not a day that exists"
    if field == "decision_maker" and not 3 <= len(value) <= 60:
        return "not a name"
    if quote is None:
        return ""
    said = [squash(x) for x in rules.lines(text)]
    piece = re.sub(r"^(rep|buyer): ?", "", squash(quote))
    if len(piece) < 2 or not any(piece in x for x in said):
        return "its quote is not in the call"
    return ""


def state(value: str, truth: str) -> str:
    if value:
        return "R" if value.lower() == truth.lower() else "W"
    return "M" if truth else "E"
