"""Made-up platform data. No merchant, person, payment or rule here is real."""
from datetime import date

TODAY = date(2027, 1, 11)

MERCHANTS = {
    "m_101": {"name": "Harbor Bike Repair", "alias": "harbor", "onboarding": "approved", "missing": None},
    "m_102": {"name": "Juniper Yoga Studio", "alias": "juniper", "onboarding": "approved", "missing": None},
    "m_103": {"name": "Copper Kettle Catering", "alias": "copper", "onboarding": "needs_document",
              "missing": "a voided check or bank letter"},
}

PAYMENTS = [
    {"id": "pay_2001", "merchant": "m_101", "amount": 240.00, "method": "card", "status": "succeeded"},
    {"id": "pay_2002", "merchant": "m_101", "amount": 85.50, "method": "ach", "status": "returned",
     "return_code": "R01", "attempts": 1},
    {"id": "pay_2003", "merchant": "m_102", "amount": 132.00, "method": "card", "status": "succeeded"},
    {"id": "pay_2004", "merchant": "m_102", "amount": 96.00, "method": "ach", "status": "returned",
     "return_code": "R02", "attempts": 1},
]

PAYOUTS = [
    {"id": "po_301", "merchant": "m_101", "amount": 1312.40, "status": "paid", "reason": None},
    {"id": "po_302", "merchant": "m_102", "amount": 708.15, "status": "on_hold",
     "reason": "bank account verification is pending"},
]

DISPUTES = [
    {"id": "dp_401", "merchant": "m_101", "payment": "pay_2001", "amount": 240.00,
     "opened": date(2027, 1, 6), "reason": "service not received"},
    {"id": "dp_402", "merchant": "m_102", "payment": "pay_2003", "amount": 132.00,
     "opened": date(2027, 1, 4), "reason": "not recognised"},
]

KNOWLEDGE = {
    "payouts": "A payout normally arrives 2 business days after it is sent. A held payout is released "
               "when the reason for the hold is cleared.",
    "ach-returns": "R01 means not enough funds: the debit may be tried again, at most 2 more times. "
                   "R02 means the account is closed: do not retry, ask the payer for another account.",
    "disputes": "Evidence for a dispute is due {window} days after it was opened.",
    "onboarding": "A merchant cannot receive payouts until every requested document is accepted.",
    "refunds": "A refund moves money, so a person approves it before it is sent.",
}

INSTRUCTIONS = ("You answer support questions about one merchant's payments. Use only tool results and the "
                "knowledge given. Never show one merchant's records to another. Hand off what you cannot do.")
