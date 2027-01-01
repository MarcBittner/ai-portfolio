"""The usual worksheet, done properly: four questions, asked of the same readings the tool gets."""

from datetime import timedelta

from .reader import cents, fold

RECENT = timedelta(days=14)


def flags(case: dict, readings: dict) -> bool:
    """True when the worksheet would stop the request: any of its four questions answers no."""
    request = readings["request"].fields
    bills = [r.fields for pid, r in readings.items() if pid.startswith("bill-") and r.fields]
    note = readings["inspection"].fields
    if not request or not note or not readings["waiver"].fields:
        return True
    left_to_bill = {fold(b["number"]["value"]): cents(b["total"]["value"]) for b in bills if b["is_bill"]}
    for line in request["lines"]:
        asked, name = cents(line["amount"]), line["budget_line"]
        # 1. The bills add up to the request.
        for number in line["bill_numbers"]:
            take = min(asked, left_to_bill.get(fold(number.removeprefix("bill ")), 0))
            left_to_bill[fold(number.removeprefix("bill "))] = left_to_bill.get(
                fold(number.removeprefix("bill ")), 0) - take
            asked -= take
        if asked > 0:
            return True
        # 2. Each line is within its budget, counting only moves the lender has signed.
        moved = sum(c if b == name else -c for a, b, c in case["signed"] if name in (a, b))
        if cents(line["amount"]) > case["budget"][name] + moved - case["paid_before"][name]:
            return True
    # 3. A waiver is there (checked above). 4. The inspector's visit is recent.
    return case["date"] - _day(note["visit_date"]["value"]) > RECENT


def _day(value: str):
    from datetime import date

    return date.fromisoformat(value)
