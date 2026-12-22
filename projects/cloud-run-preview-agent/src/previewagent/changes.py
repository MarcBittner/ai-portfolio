"""The application code each pull request adds, and the smoke checks the preview runs against it."""
import inspect
from datetime import date, timedelta

FEDERAL_HOLIDAYS = {date(2026, 11, 11), date(2026, 11, 26), date(2026, 12, 25), date(2027, 1, 1), date(2027, 1, 18)}


def eligible_for_dispute(claim: dict) -> bool:
    return claim["out_of_network"] and claim["paid"] < claim["billed"] and claim["plan_type"] != "medicare"


def idr_deadline_weekdays(negotiation_started: date) -> date:
    day, left = negotiation_started, 30 + 4
    while left:
        day += timedelta(days=1)
        if day.weekday() < 5:
            left -= 1
    return day


def idr_deadline(negotiation_started: date) -> date:
    day, left = negotiation_started, 30 + 4
    while left:
        day += timedelta(days=1)
        if day.weekday() < 5 and day not in FEDERAL_HOLIDAYS:
            left -= 1
    return day


def payer_letter(claim: dict) -> str:
    return (f"Re: claim {claim['claim_id']}. We dispute the payment of ${claim['paid']:,} "
            f"against billed charges of ${claim['billed']:,} and open negotiation.")


CLAIM = {"claim_id": "CLM-4417", "member_ssn": "000-00-0000", "out_of_network": True, "plan_type": "commercial",
         "billed": 4200, "paid": 910}


def _row(name, expected, got):
    return {"name": name, "expected": str(expected), "got": str(got), "passed": expected == got}


def smoke(check: str, fixed: bool = False) -> tuple[list[dict], str]:
    if check == "eligibility":
        rows = [_row("Underpaid out-of-network claim is accepted", True, eligible_for_dispute(CLAIM)),
                _row("In-network claim is rejected", False, eligible_for_dispute({**CLAIM, "out_of_network": False})),
                _row("Medicare claim is rejected", False, eligible_for_dispute({**CLAIM, "plan_type": "medicare"}))]
        return rows, inspect.getsource(eligible_for_dispute)
    if check == "deadline":
        compute = idr_deadline if fixed else idr_deadline_weekdays
        rows = [_row("Negotiation opened 2 Mar 2026: file by", date(2026, 4, 17), compute(date(2026, 3, 2))),
                _row("Negotiation opened 2 Nov 2026, across two holidays: file by", date(2026, 12, 22),
                     compute(date(2026, 11, 2)))]
        return rows, inspect.getsource(compute)
    letter = payer_letter(CLAIM)
    rows = [_row("Letter names the claim", True, CLAIM["claim_id"] in letter),
            _row("Letter leaves out the member's SSN", True, CLAIM["member_ssn"] not in letter)]
    return rows, inspect.getsource(payer_letter)
