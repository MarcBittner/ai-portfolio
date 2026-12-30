"""Hand-labelled cases, scored per kind of fault. The labels were written by reading the documents, not by running the checker."""
from . import check, data

L, P, D = "lease", "permit", "drawing"
DEV = (L, "thirty-six (36) months from March 3, 2025")
BUILD = (P, "within twenty-four (24) months of June 10, 2025")
ACRES, RATE = (L, "412 acres"), (L, "$950 per acre, rising 2.5% each year")
SET_D, SET_P = (D, "setback: 120 feet"), (P, "at least 150 feet from any residential property line")
CAP_D, CAP_P = (D, "86 MWac"), (P, "shall not exceed 80 MWac")
NOTICE = (L, "on sixty (60) days written notice")
CONSENT = (L, "Owner consent is required for any assignment")

# (fault, expected verdict, claim, value, rule, cites, extra)
CASES = [
    ("sound finding", "supported", "Development Term ends March 3, 2028.", "March 3, 2028", "add_months", [DEV], {}),
    ("sound finding", "supported", "Construction must begin by June 10, 2027.", "June 10, 2027", "add_months", [BUILD], {}),
    ("sound finding", "supported", "Year 1 rent is $391,400.", "$391,400", "rent_year", [ACRES, RATE], {"year": 1}),
    ("sound finding", "supported", "60 days notice ends the lease.", "60", "quoted", [NOTICE], {}),
    ("sound finding", "supported", "The layout fails the setback.", "fails", "at_least", [SET_D, SET_P], {"unit": "feet"}),
    ("invented quote", "rejected", "Curtailment is capped at 5%.", "5%", "quoted", [(L, "curtailment shall not exceed 5%")], {}),
    ("invented quote", "rejected", "30 days notice.", "30", "quoted", [(L, "on thirty (30) days written notice")], {}),
    ("invented quote", "rejected", "The permit expires after 10 years.", "10", "quoted", [(P, "expires ten (10) years after")], {}),
    ("number not in quote", "rejected", "Capacity limit is 90 MWac.", "90", "quoted", [CAP_P], {}),
    ("number not in quote", "rejected", "90 days notice.", "90", "quoted", [NOTICE], {}),
    ("wrong arithmetic", "rejected", "Development Term ends March 3, 2027.", "March 3, 2027", "add_months", [DEV], {}),
    ("wrong arithmetic", "rejected", "Year 5 rent is $391,400.", "$391,400", "rent_year", [ACRES, RATE], {"year": 5}),
    ("wrong comparison", "rejected", "The layout meets the setback.", "meets", "at_least", [SET_D, SET_P], {"unit": "feet"}),
    ("wrong comparison", "rejected", "Capacity is within the permit.", "meets", "at_most", [CAP_D, CAP_P], {"unit": "MWac"}),
    ("poor scan", "review", "Security is $185,000.", "$185,000", "quoted", [(L, "security of $185,000")], {}),
    ("documents disagree", "review", "The bond is $240,000.", "$240,000", "quoted", [(P, "decommissioning bond of $240,000")], {"topic": "decommissioning"}),
    ("meaning reversed", "rejected", "The Premises leave out 412 acres.", "412", "quoted", [ACRES], {}),
    ("meaning reversed", "rejected", "Tenant may not end the lease on 60 days notice.", "60", "quoted", [NOTICE], {}),
    ("meaning reversed", "rejected", "The permit allows any capacity above 80 MWac.", "80", "quoted", [CAP_P], {}),
]


def report() -> dict:
    classes, misses = {}, []
    for fault, want, claim, value, rule, cites, extra in CASES:
        f = {"claim": claim, "value": value, "rule": rule, "cites": [{"doc": d, "quote": q} for d, q in cites], **extra}
        got = check.verify(f, data.DOCS)["verdict"]
        c = classes.setdefault(fault, {"fault": fault, "cases": 0, "right": 0})
        c["cases"] += 1
        c["right"] += got == want
        if got != want:
            misses.append({"claim": claim, "expected": want, "got": got})
    return {"classes": list(classes.values()), "misses": misses}
