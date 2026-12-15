"""Synthetic starting state. All firms, funds, people and rules are fictional."""

COMPLIANCE_TEAM = ["Dana Okoye", "Ravi Menon", "Tess Albright"]
PEOPLE = {"marketing": ["Priya Anand", "Tomas Reyes"], "compliance": COMPLIANCE_TEAM, "legal": ["Marcus Hale"]}

NORTHFIELD = "Northfield Income Fund"
CEDAR = "Cedar Row Growth Fund"
HARBOR = "Harbor Lane Bond Fund"

_PP = "Past performance does not guarantee future results."

ASSETS = [
    {"asset_id": "A-101", "kind": "flyer", "title": "Northfield Income Fund: retail flyer", "fund": NORTHFIELD,
     "owner": "Priya Anand", "reviewer": "Dana Okoye", "text": "\n".join([
         "The Northfield Income Fund is the best way to earn monthly income.",
         "Investors receive guaranteed payments every month.",
         "The fund returned 11.4% gross over the past year.",
         '"I sleep better now," says a client since 2021.',
         "It is a safe place for retirement savings.",
         "Our team reviews every holding each quarter.",
         _PP])},
    {"asset_id": "A-102", "kind": "fact_sheet", "title": "Harbor Lane Bond Fund: fact sheet", "fund": HARBOR,
     "owner": "Priya Anand", "reviewer": "Ravi Menon", "text": "\n".join([
         "The Harbor Lane Bond Fund holds investment-grade bonds.",
         "The Harbor Lane Bond Fund is a leading choice for cautious savers.",
         "Since inception the fund returned 4.1% net per year.",
         "Bond prices fall when interest rates rise, and you can lose money.",
         _PP])},
    {"asset_id": "A-103", "kind": "pitch_book", "title": "Cedar Row Growth Fund: pitch book, page 7", "fund": CEDAR,
     "owner": "Tomas Reyes", "reviewer": "Dana Okoye", "text": "\n".join([
         "In back-tested results our strategy avoided most market drops.",
         "The fund returned 9.8% net since inception.",
         "We put your best interests first.",
         "Our team reviews every holding each quarter."])},
    {"asset_id": "A-104", "kind": "social", "title": "Cedar Row Growth Fund: social post", "fund": CEDAR,
     "owner": "Tomas Reyes", "reviewer": "Tess Albright", "text": "\n".join([
         "Guaranteed 9% every year, risk-free!",
         "Back-tested, our strategy avoided most market drops.",
         "Follow us for fund updates."])},
    {"asset_id": "A-105", "kind": "sms", "title": "Northfield Income Fund: SMS", "fund": NORTHFIELD,
     "owner": "Priya Anand", "reviewer": "Ravi Menon", "text": "\n".join([
         "Northfield Income Fund: the fund returned 6.3% net since inception.",
         "Reply STOP to opt out."])},
]

# wording may carry {0}, {1}: the numbers of the original claim, in order, replaced by the numbers of the claim being reviewed
PRECEDENTS = [
    {"id": "P-1", "rule": "SUPERLATIVE", "fund": NORTHFIELD, "decided_on": "2026-02-11",
     "original": "The Northfield Income Fund is the best way to earn monthly income.",
     "wording": "The Northfield Income Fund aims to pay monthly income.",
     "times_used": 4, "used_by": ["Dana Okoye", "Ravi Menon", "Tess Albright"]},
    {"id": "P-2", "rule": "GUARANTEE", "fund": None, "decided_on": "2026-01-20",
     "original": "Investors receive guaranteed payments every month.",
     "wording": "The fund seeks to pay investors every month, and payments can vary.",
     "times_used": 7, "used_by": ["Dana Okoye", "Ravi Menon"]},
    {"id": "P-3", "rule": "TESTIMONIAL", "fund": None, "decided_on": "2026-03-04",
     "original": '"I sleep better now," says a client since 2021.',
     "wording": '"I sleep better now," says a client since {0}, who was not paid for this statement.',
     "times_used": 2, "used_by": ["Tess Albright"]},
    {"id": "P-4", "rule": "SAFETY", "fund": None, "decided_on": "2026-02-27",
     "original": "It is a safe place for retirement savings.",
     "wording": "It is designed for retirement savings, and you can lose money.",
     "times_used": 3, "used_by": ["Dana Okoye", "Tess Albright"]},
    {"id": "P-5", "rule": "SUPERLATIVE", "fund": HARBOR, "decided_on": "2026-03-18",
     "original": "The Harbor Lane Bond Fund is a leading choice for savers.",
     "wording": "The Harbor Lane Bond Fund is designed for savers who want bond income.",
     "times_used": 1, "used_by": ["Ravi Menon"]},
    {"id": "P-6", "rule": "PASTPERF", "fund": NORTHFIELD, "decided_on": "2026-04-02",
     "original": "Northfield Income Fund: the fund returned 6.3% net since inception.",
     "wording": "Northfield Income Fund: the fund returned {0}% net since inception, as of the last quarter end.",
     "times_used": 5, "used_by": ["Dana Okoye", "Ravi Menon"]},
]

ESCALATIONS = [
    {"asset": "A-103", "n": 0, "by": "Dana Okoye",
     "reason": "Back-tested results in a pitch book that retail clients can see; needs a legal reading."},
]

SAMPLE_SUBMISSION = "\n".join([
    "The Cedar Row Growth Fund is the leading growth fund in its class.",
    "Hypothetical growth of $10,000 would have earned $31,000.",
    "Talk to us about your goals.",
])
