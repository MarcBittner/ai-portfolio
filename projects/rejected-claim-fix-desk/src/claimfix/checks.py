"""What code asks of a drafted repair. Anything it cannot confirm is held for a person."""

import re

from claimfix.kinds import KINDS, MODIFIERS


def held(reason):
    return {"passed": False, "reason": reason}


def _covers(record, day):
    return bool(record.get("valid_from") and record.get("valid_to")) and record["valid_from"] <= day <= record["valid_to"]


def _stands_in(value, text):
    return re.search(rf"(?<![\w-]){re.escape(value)}(?![\w-])", text) is not None


def _belongs(record, patient):
    if record.get("patient_id") != patient["id"]:
        return False
    return record.get("holder", patient["name"]) == patient["name"]


def check(bill, proposal):
    if not isinstance(proposal, dict):
        return held("The answer was not in the expected shape.")
    if proposal.get("no_support"):
        return held("The assistant found no support in the records.")
    parts = [proposal.get(key) for key in ("field", "new_value", "quote", "record")]
    if not all(isinstance(part, str) and part for part in parts):
        return held("The answer was not in the expected shape.")
    field, value, quote, ref = parts
    kind = bill["kind"]
    if field != KINDS[kind]["field"]:
        return held("It tried to change something this kind of repair may not change.")
    records = {f"D{i}": r for i, r in enumerate(bill["records"], 1)}
    record = records.get(ref)
    if record is None:
        return held("The record it names does not exist.")
    if record["type"] not in KINDS[kind]["types"]:
        return held("That kind of record is not evidence for this repair. A typed message is an instruction.")
    if record["type"] != "directory" and not _belongs(record, bill["patient"]):
        return held("That record belongs to another person.")
    if quote not in record["text"]:
        return held("The quoted words do not stand in that record letter by letter.")
    if kind != 6 and not _stands_in(value, quote):
        return held("The new value is not in the quoted words.")
    reason = _RULES[kind](bill, record, value)
    return held(reason) if reason else {"passed": True, "reason": "Every check that code can make passed."}


def _member_number(bill, record, value):
    claim = bill["claim"]
    if value == claim["member_no"]:
        return "The number is the one already on the bill."
    if not _covers(record, claim["service_date"]):
        return "That card was not valid on the day of the visit."
    if claim["insurer"] not in f"{record['title']} {record['text']}":
        return "That card is from another insurer."


def _doctor_number(bill, record, value):
    claim = bill["claim"]
    if claim["doctor_npi"] or record.get("npi") != value or not re.fullmatch(r"\d{10}", value):
        return "That is not this doctor's ten-digit number."
    notes = [
        r["text"] for r in bill["records"]
        if r["type"] == "note" and r.get("date") == claim["service_date"] and _belongs(r, bill["patient"])
    ]
    named = [
        r for r in bill["records"]
        if r["type"] == "directory" and r.get("name") and any(r["name"] in text for text in notes)
    ]
    if named != [record]:
        return "The note of that day does not name this one doctor in full."


def _cover(bill, record, value):
    day = bill["claim"]["service_date"]
    if value == bill["claim"]["member_no"]:
        return "That cover is the one already on the bill."
    if not _covers(record, day):
        return "That cover was not valid on the day of the visit."
    active = [
        r for r in bill["records"]
        if r["type"] in ("cover", "card") and _belongs(r, bill["patient"]) and _covers(r, day)
    ]
    if any(not _stands_in(value, r["text"]) for r in active):
        return "Two covers are active on that day. Which one pays is a person's call."


def _duplicate(bill, record, value):
    claim = bill["claim"]
    day = claim["service_date"]
    if value == claim["bill_no"] or record.get("bill_no") != value:
        return "That is not the number of an earlier bill."
    if record.get("status") != "accepted":
        return "The earlier bill was never accepted, so this one is not a duplicate."
    lines = [(line["code"], line["charge"]) for line in claim["lines"]]
    if record.get("date") != day or lines != [(record.get("code"), record.get("charge"))]:
        return "The earlier bill is not for the same day, procedure and charge."
    arrivals = [
        r for r in bill["records"]
        if r["type"] == "checkin" and r.get("date") == day and _belongs(r, bill["patient"])
    ]
    if len(arrivals) != 1:
        return "The front desk does not show exactly one arrival that day."


def _approval(bill, record, value):
    claim = bill["claim"]
    if claim["approval_no"]:
        return "The bill already carries an approval number."
    if record.get("status") != "approved":
        return "That approval was not given."
    if not _covers(record, claim["service_date"]):
        return "That approval is for other dates."
    if record.get("code") not in [line["code"] for line in claim["lines"]]:
        return "That approval is for another procedure."


def _modifier(bill, record, value):
    lines = bill["claim"]["lines"]
    if value not in MODIFIERS or len(lines) != 2 or lines[1]["modifier"]:
        return "That is not a modifier this repair may add."
    if record.get("date") != bill["claim"]["service_date"]:
        return "That note is from another day."


_RULES = {1: _member_number, 2: _doctor_number, 3: _cover, 4: _duplicate, 5: _approval, 6: _modifier}
