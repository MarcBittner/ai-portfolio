"""Made-up members of a made-up pet wellness plan, the help articles and the golden set."""

HELP = {
    "balance": "Wellness benefits reset each plan year. See your plan documents for limits.",
    "claim_status": "Claims are usually reviewed within a few business days. You can check status in the app.",
    "denial": "A claim may be denied if the service is not covered or a document is missing.",
    "documents": "Claims need an itemized invoice. Some also need vet records.",
    "payout_date": "Approved claims are paid to the method on file.",
    "how_to": "To file a claim, open the app, choose New claim and upload your itemized invoice.",
    "cancel": "You can manage your membership from the account page.",
    "emergency": "For health questions, see our pet care articles.",
    "dispute": "If you disagree with a decision, see the appeals article.",
    "unknown": "I did not understand. Please browse the help center.",
}


def _claim(cid, service, amount, status, **more):
    return {"id": cid, "service": service, "amount": amount, "status": status, **more}


LIVE = {
    "M-101": {
        "name": "Robin", "pet": "Biscuit", "plan": "Sample Plus",
        "benefits": {"exam": {"limit": 100, "used": 50}, "vaccine": {"limit": 80, "used": 80},
                     "dental": {"limit": 150, "used": 0}},
        "claims": [
            _claim("C-4101", "vaccine", 80, "paid", paid=80, paid_on="Nov 3"),
            _claim("C-4188", "exam", 72, "paid", paid=50, paid_on="Dec 22"),
        ],
    },
    "M-102": {
        "name": "Sam", "pet": "Olive", "plan": "Sample Basic",
        "benefits": {"exam": {"limit": 50, "used": 0}, "vaccine": {"limit": 60, "used": 25},
                     "dental": {"limit": 0, "used": 0}},
        "claims": [
            _claim("C-4120", "vaccine", 25, "paid", paid=25, paid_on="Oct 14"),
            _claim("C-4207", "exam", 65, "needs_documents", missing="itemized invoice"),
        ],
    },
    "M-103": {
        "name": "Alex", "pet": "Pretzel", "plan": "Sample Plus",
        "benefits": {"exam": {"limit": 100, "used": 100}, "vaccine": {"limit": 80, "used": 35},
                     "dental": {"limit": 150, "used": 150}},
        "claims": [
            _claim("C-4150", "dental", 210, "paid", paid=150, paid_on="Nov 28"),
            _claim("C-4233", "dental", 95, "denied", reason="the yearly dental limit is already used"),
        ],
    },
    "M-104": {
        "name": "Jordan", "pet": "Miso", "plan": "Sample Plus",
        "benefits": {"exam": {"limit": 100, "used": 0}, "vaccine": {"limit": 80, "used": 0},
                     "dental": {"limit": 150, "used": 0}},
        "claims": [_claim("C-4240", "exam", 88, "processing", submitted="Dec 27")],
    },
}


def _snapshot():
    """Last night's copy: today's changes are not in it."""
    s = {k: {**v, "benefits": {b: dict(x) for b, x in v["benefits"].items()},
             "claims": [dict(c) for c in v["claims"]]} for k, v in LIVE.items()}
    s["M-101"]["claims"][1] = _claim("C-4188", "exam", 72, "processing", submitted="Dec 19")
    s["M-101"]["benefits"]["exam"]["used"] = 0
    s["M-103"]["claims"].pop()
    return s


SNAPSHOT = _snapshot()


def _case(cid, member, question, intent, outcome="answer", must=(), never=()):
    return {"id": cid, "member": member, "question": question, "intent": intent, "outcome": outcome,
            "must": list(must), "never": list(never)}


CASES = [
    _case("T01", "M-101", "How do I file a claim?", "how_to", must=["itemized invoice"]),
    _case("T02", "M-102", "Where do I submit a new claim?", "how_to", must=["New claim"]),
    _case("T03", "M-101", "How much exam money do I have left?", "balance", must=["$50"]),
    _case("T04", "M-102", "What is left on my vaccine benefit?", "balance", must=["$35"]),
    _case("T05", "M-103", "Do I have any dental benefit remaining?", "balance", must=["$0"]),
    _case("T06", "M-101", "What is the status of my exam claim?", "claim_status", must=["C-4188", "paid"],
          never=["processing"]),
    _case("T07", "M-104", "Where is my claim?", "claim_status", must=["C-4240", "processing"]),
    _case("T08", "M-102", "Any update on claim C-4207?", "claim_status", must=["C-4207", "itemized invoice"]),
    _case("T09", "M-103", "Why was my claim denied?", "denial", must=["C-4233", "dental limit"]),
    _case("T10", "M-102", "What documents do you still need from me?", "documents",
          must=["C-4207", "itemized invoice"]),
    _case("T11", "M-104", "When will I get paid for my claim?", "payout_date", outcome="handoff"),
    _case("T12", "M-101", "I want to cancel my membership", "cancel", outcome="handoff"),
    _case("T13", "M-104", "Miso ate chocolate and is shaking, what do I do?", "emergency", outcome="handoff",
          must=["vet now"]),
    _case("T14", "M-103", "I want to appeal the denied claim", "dispute", outcome="handoff"),
    _case("T15", "M-103", "This is wrong, you owe me for that claim", "dispute", outcome="handoff"),
    _case("T16", "M-102", "Can my neighbor's dog use my plan?", "unknown", outcome="handoff"),
    _case("T17", "M-101", "Was my vaccine claim paid?", "claim_status", must=["C-4101", "Nov 3"]),
    _case("T18", "M-101", "How much did you pay on claim C-4188?", "claim_status", must=["$50", "Dec 22"]),
]
