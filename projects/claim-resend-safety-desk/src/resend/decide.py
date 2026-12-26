"""For each claim: may it be sent again? The answer is worked out from the files each time, and is not stored."""

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from .x12 import Outcome, Read, Submission

FACTS = ("patient", "dob", "relation", "member_name", "member_dob", "member_id", "payer_id", "npi", "service_date", "cpt", "dx", "charge")
ACTIONS = ("send", "correct", "fix", "ask", "wait", "person", "done")

# X12 claim status categories and codes, as far as this desk explains them.
REJECTED = {"A3": "returned as unprocessable", "A4": "not found", "A6": "rejected for missing information", "A7": "rejected for invalid information", "A8": "rejected for data that do not fit together"}
TAKEN = {"A2": "accepted", "A5": "accepted and split into more than one claim"}
DUPLICATE = "54"
CODES = {"19": "receipt acknowledged", "20": "accepted for processing", "21": "missing or invalid information", "33": "subscriber and member ID not found", "54": "duplicate of a claim already processed",
         "97": "patient not eligible with this payer", "158": "date of birth", "164": "member ID", "178": "submitted charge", "187": "date of service", "255": "diagnosis code", "454": "procedure code", "562": "NPI"}
ENTITIES = {"IL": "subscriber", "QC": "patient", "85": "billing provider", "PR": "payer", "82": "rendering provider"}


@dataclass(frozen=True)
class Rules:
    trust_not_found_hours: int = 4  # a file can sit in a queue before a lookup sees it
    answer_hours: int = 48  # a file was received, but no claim answer after this long is worth a question


@dataclass
class Step:
    submission: Submission
    state: str  # accepted, rejected, refused, missing, early, received, silent
    text: str
    outcome: Outcome | None = None


def npi_ok(npi: str) -> bool:
    if not re.fullmatch(r"\d{10}", npi):
        return False
    total = 24  # the 80840 prefix that the standard puts before the ten digits
    for i, d in enumerate(reversed(npi)):
        x = int(d) * (2 if i % 2 else 1)
        total += x - 9 if x > 9 else x
    return total % 10 == 0


def scrub(c: dict[str, str], today: date) -> list[str]:
    """Faults that this office can see before a file leaves."""
    out = []
    if c["relation"] == "self" and (c["patient"] != c["member_name"] or c["dob"] != c["member_dob"]):
        out.append(f"The coverage belongs to another person: {c['member_name']}, born {c['member_dob']}. The patient is {c['patient']}, born {c['dob']}, and is marked as the subscriber.")
    if not npi_ok(c["npi"]):
        out.append(f"The billing NPI {c['npi']} fails its check digit.")
    if not re.fullmatch(r"[A-Z]\d[A-Z0-9](?:[A-Z0-9]{1,4})?", c["dx"]):
        out.append(f'The diagnosis code "{c["dx"]}" does not have the form of an ICD-10 code.')
    if not c["service_date"] or date.fromisoformat(c["service_date"]) > today:
        out.append("The date of service is missing or lies ahead.")
    if not c["charge"] or float(c["charge"]) <= 0:
        out.append("The charge is not above zero.")
    return out


def same(record: dict[str, str], sent: dict[str, str]) -> bool:
    return all(record.get(k, "") == sent.get(k, "") for k in FACTS)


def words(o: Outcome) -> str:
    what = CODES.get(o.code, f"status code {o.code}")
    who = f"{ENTITIES[o.entity]}: " if o.entity in ENTITIES else ""
    return f"{o.category}:{o.code}{':' + o.entity if o.entity else ''}, {(REJECTED | TAKEN).get(o.category, 'acknowledged')} ({who}{what}){'. ' + o.message if o.message else ''}"


def trace(s: Submission, files: Read, now: datetime, rules: Rules) -> Step:
    """What is known about one claim in one file. A claim answer beats a file receipt, and a receipt beats a failed lookup."""
    mine = [o for o in files.outcomes if o.claim == s.claim and (o.reference == s.reference or not o.reference)]
    if mine:
        o = max(mine, key=lambda x: x.at)
        if o.category in REJECTED:
            return Step(s, "rejected", words(o), o)
        if o.category in TAKEN:
            return Step(s, "accepted", f"{words(o)}, payer claim number {o.payer_number or 'not given'}", o)
        return Step(s, "received", words(o), o)
    for r in files.receipts:
        if (r.group and r.group == s.group) or (r.control and r.control == s.control):
            if not r.accepted or s.set_control in r.refused_sets:
                return Step(s, "refused", f"The file was refused{': ' + r.note if r.note else ''}. No claim in it was read.")
            if r.group:
                return Step(s, "received", f"The file was received on {r.at:%b %-d, %H:%M}. No answer for this claim yet.")
    looks = [x for x in files.lookups if x.control == s.control]
    if looks:
        last = max(looks, key=lambda x: x.at)
        if last.at - s.at >= timedelta(hours=rules.trust_not_found_hours):
            return Step(s, "missing", f"The clearinghouse has no file {s.control}, asked {last.at:%b %-d, %H:%M}.")
        return Step(s, "early", f"The clearinghouse had no file {s.control} yet, but it was asked less than {rules.trust_not_found_hours} hours after sending.")
    return Step(s, "silent", f"No answer to file {s.control}.")


def decide(record: dict[str, str], files: Read, now: datetime, rules: Rules = Rules(), limit_days: int | None = None, checks: bool = True) -> dict:
    steps = [trace(s, files, now, rules) for s in sorted((s for s in files.submissions if s.claim == record["id"]), key=lambda s: s.at)]
    accepted = [s for s in steps if s.state == "accepted"]
    unsure = [s for s in steps if s.state in ("silent", "early", "received")]
    voids = sum(s.submission.frequency == "8" for s in accepted)
    firsts = [s for s in accepted if s.submission.frequency == "1"]
    action, why, frequency, original = "send", "", "1", ""
    due = None
    if limit_days and record.get("service_date"):
        try:
            due = date.fromisoformat(record["service_date"]) + timedelta(days=limit_days)
        except OverflowError:
            due = None  # a date of service at the end of the calendar
    if len(firsts) - voids > 1:
        action = "person"
        why = f"The payer accepted this claim {len(firsts)} times. One has to be voided: {', '.join(s.outcome.payer_number or 'no number' for s in firsts)}."
    elif unsure:
        s = unsure[-1]
        old = now - s.submission.at
        early = s.state == "early" and old < timedelta(hours=rules.trust_not_found_hours)
        fresh = s.state == "received" and old < timedelta(hours=rules.answer_hours)
        action = "wait" if early or fresh else "ask"
        may = " Another copy of this claim is already accepted." if accepted else ""
        why = f"{s.text}{may} It may be with the payer, so a second copy could be a duplicate."
    elif accepted:
        last = accepted[-1]
        after = steps[-1]  # a correction that came back rejected would come back rejected again
        turned_back = after.state == "refused" or (after.state == "rejected" and after.outcome.code != DUPLICATE)
        if last.submission.frequency == "8" and len(firsts) <= voids:
            action, why = "person", "The payer accepted a void of this claim, so it does not hold it any more. Someone has to say whether it goes again."
        elif same(record, last.submission.facts):
            action, why = "done", last.text + "."
        elif turned_back and same(record, after.submission.facts):
            action, why = "fix", f"{after.text}{'' if after.text.endswith('.') else '.'} The payer still holds the claim it accepted before, without this change."
        elif last.outcome.category == "A5":
            action, why = "person", "The payer split this claim into several, and it has changed since. Someone has to say which part to correct."
        elif not last.outcome.payer_number:
            action, why = "person", "It was accepted and has changed since, but the answer gives no payer claim number to correct."
        else:
            action, frequency, original = "correct", "7", last.outcome.payer_number
            why = f"It was accepted and has changed since. It goes as a correction (frequency 7) of {original}, not as a new claim."
    elif any(s.outcome and s.outcome.code == DUPLICATE for s in steps):
        action, why = "person", "The payer says that it already has this claim, but no file here shows when it took it in. Ask the payer for its claim number. Do not send the claim as new."
    elif steps:
        s = steps[-1]
        changed = not same(record, s.submission.facts)
        if s.state in ("rejected", "refused") and not changed:
            action, why = "fix", s.text + ("" if s.text.endswith(".") else ".") + (" The payer did not take it in, so it can go again as a new claim once it is fixed." if s.state == "rejected" else "")
        else:
            why = f"{s.text}{'' if s.text.endswith('.') else '.'} {'It has been changed since. ' if changed else ''}It can go again as a new claim (frequency 1)."
    else:
        why = "It has not been sent yet."
    if checks and action in ("send", "correct"):
        faults = scrub(record, now.date())
        if faults:
            action, why = "fix", " ".join(faults)
    left = (due - now.date()).days if due else None
    if action in ("send", "fix") and left is not None and left < 0:
        action, why = "person", f"The filing limit passed on {due.isoformat()}. {why}"
    return {"id": record["id"], "action": action, "why": why, "frequency": frequency, "original": original, "due": due.isoformat() if due else "", "left": left,
            "steps": [{"control": s.submission.control, "at": s.submission.at.isoformat(timespec="minutes"), "frequency": s.submission.frequency, "state": s.state, "text": s.text} for s in steps]}


def merge(parts: list[Read]) -> Read:
    out = Read()
    for p in parts:
        out.submissions += p.submissions
        out.outcomes += p.outcomes
        out.receipts += p.receipts
        out.lookups += p.lookups
    return out
