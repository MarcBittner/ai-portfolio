"""Made-up releases, loans and loan document templates."""

ENVS = ["QA", "Stage", "Production", "Partner sandbox", "Customer UAT"]
EXTENDED = ["Partner sandbox", "Customer UAT"]
APPROVERS = ["QA lead", "Product owner", "Release manager"]

LOANS = [
    {"id": "L-1001", "borrower": "Avery Sample", "amount": 412000, "rate": 6.375, "months": 360, "fees": 6180, "state": "CA"},
    {"id": "L-1002", "borrower": "Jordan Example", "amount": 265500, "rate": 6.125, "months": 180, "fees": 3940, "state": "TX"},
    {"id": "L-1003", "borrower": "Riley Placeholder", "amount": 689000, "rate": 6.875, "months": 360, "fees": 9420, "state": "NY"},
]

BLACKOUTS = [
    {"start": "2027-01-01", "end": "2027-01-03", "why": "New Year freeze"},
    {"start": "2027-01-28", "end": "2027-02-01", "why": "Month-end closing volume"},
]

PRODUCTION = {"doc-engine": "4.11.0", "esign-api": "2.7.3", "compliance-rules": "2026.12.1"}

PARITY = {
    "Partner sandbox": {"doc-engine": "4.10.2", "esign-api": "2.7.3", "compliance-rules": "2026.11.4"},
    "Customer UAT": dict(PRODUCTION),
}

RELEASES = {
    "R-4.12": {
        "title": "Disclosure wording and e-sign consent",
        "date": "2027-01-07",
        "versions": {"doc-engine": "4.12.0", "compliance-rules": "2027.01.0"},
        "files": ["templates/closing_disclosure", "templates/esign_consent", "calc/finance_charge"],
        "needs": {},
        "tickets": [
            {"key": "DOC-311", "summary": "New e-sign consent sentence", "status": "Done", "doc": "E-sign Consent", "field": "Consent"},
            {"key": "DOC-318", "summary": "Show loan term in years on the Closing Disclosure", "status": "Done", "doc": "Closing Disclosure", "field": "Loan term"},
        ],
        "it": [{"key": "IT-902", "summary": "Add the new signing certificate to QA and Stage", "status": "Done"}],
    },
    "R-4.13": {
        "title": "Promissory note late-charge clause",
        "date": "2027-01-29",
        "versions": {"doc-engine": "4.13.0"},
        "files": ["templates/promissory_note", "calc/finance_charge"],
        "needs": {"compliance-rules": "2027.01.0"},
        "tickets": [
            {"key": "DOC-327", "summary": "Late charge after 10 days instead of 15", "status": "In QA", "doc": "Promissory Note", "field": "Late charge"},
        ],
        "it": [{"key": "IT-915", "summary": "Rundeck node access for the new render host", "status": "Open"}],
    },
}


def payment(loan):
    r = loan["rate"] / 1200
    return loan["amount"] * r / (1 - (1 + r) ** -loan["months"])


def render(loan, release=None):
    """Loan package as {document: {field: text}}. release=None renders what production makes today."""
    pay = payment(loan)
    interest = pay * loan["months"] - loan["amount"]
    charge = interest + loan["fees"]
    docs = {
        "Closing Disclosure": {
            "Borrower": loan["borrower"],
            "Loan amount": f"${loan['amount']:,.2f}",
            "Interest rate": f"{loan['rate']:.3f}%",
            "Loan term": f"{loan['months']} months",
            "Monthly principal and interest": f"${pay:,.2f}",
            "Finance charge": f"${charge:,.2f}",
        },
        "Promissory Note": {
            "Promise to pay": f"${loan['amount']:,.2f}",
            "Late charge": "5% of the payment after 15 days",
            "Governing state": loan["state"],
        },
        "E-sign Consent": {
            "Consent": "You agree to receive and sign documents electronically.",
            "Withdrawal": "You may withdraw consent in writing at any time.",
        },
    }
    if release == "R-4.12":
        docs["E-sign Consent"]["Consent"] = "You agree to receive, review and sign documents electronically."
        docs["Closing Disclosure"]["Loan term"] = f"{loan['months'] // 12} years"
        # The defect the comparison is there to catch: fees dropped from the finance charge.
        docs["Closing Disclosure"]["Finance charge"] = f"${interest:,.2f}"
    if release == "R-4.13":
        docs["Promissory Note"]["Late charge"] = "5% of the payment after 10 days"
    return docs
