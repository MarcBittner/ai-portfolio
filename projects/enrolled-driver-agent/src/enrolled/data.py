"""Invented borrowers, lenders, carriers and help passages."""

from datetime import date, timedelta

OPT_OUT_WINDOW_DAYS = 30
MAX_DEDUCTIBLE = 1000


def _b(bid, first, last, zip_code, loan4, lender, state, car, carrier, monthly, enrolled_days_ago, own):
    return {"id": bid, "first": first, "last": last, "zip": zip_code, "loan_last4": loan4, "lender": lender, "state": state, "car": car,
            "carrier": carrier, "monthly": monthly, "enrolled_days_ago": enrolled_days_ago, "own_insurance": own}


BORROWERS = {b["id"]: b for b in (
    _b("b1", "Dana", "Okafor", "76102", "4471", "Harbor Point Auto Refinance", "TX", "2021 compact SUV", "Northfield Mutual", 148, 9, True),
    _b("b2", "Luis", "Marrero", "84060", "0932", "Cedar Valley Credit Union", "UT", "2019 pickup", "Blue Mesa Casualty", 171, 24, False),
    _b("b3", "Priya", "Raman", "30309", "7718", "Harbor Point Auto Refinance", "GA", "2022 sedan", "Arrowline Insurance", 133, 3, True),
    _b("b4", "Marcus", "Bell", "43215", "2260", "Cedar Valley Credit Union", "OH", "2020 hatchback", "Keystone Road", 119, 41, False),
)}


def enrollment(borrower: dict, today: date) -> dict:
    start = today - timedelta(days=borrower["enrolled_days_ago"])
    return {
        "lender": borrower["lender"], "car": borrower["car"], "carrier": borrower["carrier"], "monthly_premium": borrower["monthly"],
        "policy_number": f"SAMPLE-{borrower['loan_last4']}", "starts": start.isoformat(),
        "full_refund_until": (start + timedelta(days=OPT_OUT_WINDOW_DAYS)).isoformat(),
        "liability": "50/100/50", "comprehensive_deductible": 500, "collision_deductible": 500, "lienholder": borrower["lender"],
    }


QUOTES = (("Northfield Mutual", 1.00), ("Blue Mesa Casualty", 0.93), ("Arrowline Insurance", 1.07), ("Keystone Road", 0.97), ("Tallgrass Indemnity", 1.12))


def quotes(borrower: dict) -> list[dict]:
    base = borrower["monthly"]
    rows = [{"carrier": c, "monthly": round(base * f), "liability": "50/100/50", "deductibles": 500, "current": c == borrower["carrier"]}
            for c, f in QUOTES]
    for r in rows:
        if r["current"]:
            r["monthly"] = base
    return sorted(rows, key=lambda r: r["monthly"])


PASSAGES = (
    ("H-01", "Why you were enrolled", "When you refinanced, your lender required insurance on the car and enrolled you in a policy so the loan is "
     "protected. You may opt out at any time."),
    ("H-02", "Opting out", "You can opt out by chat, text, email or phone. No reason is required. If you opt out within 30 days of the start date, "
     "any premium paid is refunded in full. After that, the unused part is refunded."),
    ("H-03", "What the lender requires", "While the loan is open the car needs comprehensive and collision cover with deductibles of 1000 dollars "
     "or less, and the lender listed as lienholder. State liability minimums also apply."),
    ("H-04", "Proof of your own insurance", "Send the insurer name, policy number, expiry date and your comprehensive and collision deductibles. "
     "It is checked against the lender requirements and written back to the loan record."),
    ("H-05", "Billing", "The premium is billed monthly, separately from the loan payment. The first charge is on the policy start date."),
    ("H-06", "Lapse and lender-placed cover", "If the car has no qualifying insurance, the lender may buy cover for its own interest and add the cost "
     "to the loan. That cover usually costs more and protects the lender, not you."),
    ("H-07", "Accidents and claims", "Claims are handled by the insurer named on the policy. A licensed agent can start the claim with you."),
    ("H-08", "Renewal and re-shopping", "Before each renewal the policy is compared across carriers again, using the same cover limits."),
    ("H-09", "Your data", "The lender shares your name, address, car and loan details to set up the policy. You can ask for a copy or deletion "
     "through a licensed agent."),
    ("H-10", "Stopping messages", "Replying STOP ends text messages. It does not cancel or change any policy."),
)
