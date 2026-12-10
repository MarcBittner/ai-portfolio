"""Turns a rejected claim into one proposed fix. Plain code: no model decides what happens to a claim."""
from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta

TODAY = date(2026, 3, 2)
REFILL_THRESHOLD = 0.75

REJECTS = {
    "ADH": "Refill overdue",
    "07": "M/I Cardholder ID",
    "65": "Patient Is Not Covered",
    "70": "Product/Service Not Covered",
    "75": "Prior Authorization Required",
    "76": "Plan Limitations Exceeded",
    "79": "Refill Too Soon",
    "88": "DUR Reject Error",
}

NOTE_FLAGS = {
    "travel": r"\b(vacation|travel\w*|out of town|trip|abroad|leaving (on|for))\b",
    "dose_change": (
        r"\b(dose (was )?(changed|increased|doubled|raised)|now takes?|new directions|twice (a day|daily) now)\b"
    ),
    "allergy": r"\b(allerg\w+|anaphyla\w+|hives|swelled|swelling)\b",
    "stopped": r"\b(stopped taking|no longer takes?|quit taking|discontinued)\b",
    "cost": r"\b(cost\w*|expensive|afford\w*|copay)\b",
    "no_text": r"\b(no texts?|do not text|don't text|call only)\b",
}


@dataclass
class Fix:
    action: str
    title: str
    audience: str  # prescriber | patient | payer | pharmacist
    evidence: list[str] = field(default_factory=list)
    changes: dict = field(default_factory=dict)
    send_on: str | None = None
    needs_reason: bool = False
    allowed: bool = True

    def to_dict(self) -> dict:
        return asdict(self)


def note_flags(note: str) -> list[str]:
    return [name for name, pattern in NOTE_FLAGS.items() if re.search(pattern, note, re.I)]


def earliest_refill(last_fill: str, last_days_supply: int) -> date:
    return date.fromisoformat(last_fill) + timedelta(days=math.ceil(last_days_supply * REFILL_THRESHOLD))


def adherence(fills: list[list]) -> tuple[date, int]:
    """Run-out date and proportion of days covered (%) from the first fill to today. Early refills carry over."""
    start = covered_until = date.fromisoformat(fills[0][0])
    covered = 0
    for filled, days in fills:
        begin = max(date.fromisoformat(filled), covered_until)
        covered_until = begin + timedelta(days=days)
        covered += max(0, (min(covered_until, TODAY) - begin).days)
    period = (TODAY - start).days
    return covered_until, round(100 * covered / period) if period else 100


def resolve(reject_code: str, facts: dict) -> Fix:
    note = facts.get("note", "")
    flags = set(note_flags(note))
    noted = [f'Counter note: "{note}"'] if note else []

    if "stopped" in flags:
        return Fix("confirm_therapy", "Confirm the patient is still on this medicine", "prescriber",
                   noted + ["A note says therapy may have stopped, so the claim is not reworked."])

    if reject_code == "ADH":
        run_out, pdc = adherence(facts["fills"])
        ev = [f"Supply ran out {run_out.isoformat()}, {(TODAY - run_out).days} days ago",
              f"Covered {pdc}% of days since {facts['fills'][0][0]} (80% is the usual adherence target)"]
        if "cost" in flags:
            return Fix("cost_call", "Pharmacist calls the patient about cost", "pharmacist", ev + noted)
        if "no_text" in flags:
            return Fix("phone_call", "Call the patient: they asked not to be texted", "pharmacist", ev + noted)
        return Fix("refill_reminder", "Send a refill reminder text", "patient", ev + noted,
                   {"due": run_out.isoformat()})

    if reject_code == "07":
        card = facts.get("card_member_id")
        sent = facts.get("submitted_member_id")
        if card and card != sent:
            return Fix("fix_member_id", "Correct the cardholder ID and resubmit", "payer",
                       [f"Claim was sent with ID {sent}", f"Scanned card on file reads {card}"],
                       {"submitted_member_id": card})
        return Fix("request_card", "Ask the patient for a current insurance card", "patient",
                   ["No card on file disagrees with the submitted ID, so the right ID is unknown."])

    if reject_code == "65":
        return Fix("request_card", "Ask the patient for a current insurance card", "patient",
                   [f"{facts.get('coverage_note', 'The plan reports no active coverage')}."])

    if reject_code == "79":
        due = earliest_refill(facts["last_fill"], facts["last_days_supply"])
        ev = [f"Last filled {facts['last_fill']} for {facts['last_days_supply']} days",
              f"Plan pays again at 75% used: {due.isoformat()}"]
        if "dose_change" in flags:
            return Fix("request_new_sig", "Get an updated prescription for the new dose", "prescriber", ev + noted)
        if "travel" in flags:
            return Fix("vacation_override", "Request a vacation supply override", "payer", ev + noted,
                       {"override": "vacation"}, needs_reason=True)
        if due <= TODAY:
            return Fix("resubmit_now", "Resubmit: the refill date has passed", "payer", ev)
        return Fix("schedule_refill", f"Schedule the resubmission for {due.isoformat()}", "patient", ev,
                   send_on=due.isoformat())

    if reject_code == "76":
        qty, limit, per_day = facts["qty"], facts["plan_max_qty"], facts["per_day"]
        if qty <= limit:
            return Fix("manual_review", "Call the plan: the quantity is within the limit on file", "pharmacist",
                       [f"Billed {qty}, limit on file {limit}"])
        days = int(limit // per_day)
        return Fix("reduce_quantity", f"Bill {limit} units ({days} days) and resubmit", "patient",
                   [f"Billed {qty} units", f"Plan limit is {limit} units, which is {days} days at {per_day} a day"],
                   {"qty": limit})

    if reject_code == "70":
        alt = next((a for a in facts.get("alternatives", []) if a["covered"]), None)
        if alt:
            return Fix("request_switch", f"Ask the prescriber to switch to {alt['drug']}", "prescriber",
                       [f"{alt['drug']} is on the plan formulary, tier {alt['tier']}",
                        "A switch needs a new prescription; the pharmacy cannot substitute on its own."] + noted)
        return Fix("quote_cash", "Offer the patient the cash price", "patient",
                   ["No covered alternative is on the formulary", f"Cash price ${facts['cash_price']}"])

    if reject_code == "75":
        pa = facts.get("pa_number")
        if pa and date.fromisoformat(facts["pa_expires"]) >= TODAY:
            return Fix("attach_pa", "Attach the approval on file and resubmit", "payer",
                       [f"Approval {pa} is valid through {facts['pa_expires']}"], {"pa_on_claim": pa})
        ev = [f"Approval {pa} expired {facts['pa_expires']}"] if pa else ["No approval on file"]
        return Fix("request_pa", "Send the prescriber a prior authorization request", "prescriber", ev + noted)

    if reject_code == "88":
        ev = [f"Interaction check: {facts['interaction']}"] + noted
        if "allergy" in flags:
            return Fix("refer_prescriber", "Do not override: send to the prescriber", "prescriber",
                       ev + ["An allergy is noted, so the override is locked."])
        return Fix("dur_override", "Pharmacist decides whether to override", "pharmacist", ev,
                   {"override": "dur"}, needs_reason=True)

    return Fix("manual_review", "No rule for this reject code: work it by hand", "pharmacist",
               [f"Reject code {reject_code}"], allowed=False)
