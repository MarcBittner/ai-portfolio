from __future__ import annotations

import re

CARC = {
    "197": ("authorization expired", "Precertification/authorization absent"),
    "16": ("diagnosis missing on order", "Claim lacks information needed for adjudication"),
    "27": ("eligibility lapsed", "Coverage terminated before the date of service"),
}

DOCS = {
    "D-01": ("Payer remittance advice", "REMITTANCE ADVICE 2026-12-09\nClaim CLM-48211  Patient P-1001 (A. Rivera, ph 555-0101)\nAdalimumab 40mg x2  Billed $6,420.00  Paid $0.00\nAdjustment CO-197: Precertification/authorization absent.\nQuestions: provider services 800-555-0140."),
    "D-02": ("Payer remittance advice", "REMITTANCE ADVICE 2026-12-10\nClaim CLM-48377  Patient P-1002 (J. Whitfield, ph 555-0102)\nAbemaciclib 150mg x56  Billed $11,980.00  Paid $0.00\nAdjustment CO-16: Claim lacks information needed for adjudication (diagnosis)."),
    "D-03": ("Payer remittance advice", "REMITTANCE ADVICE 2026-12-08\nClaim CLM-48102  Patient P-1004 (S. Nakamura, ph 555-0104)\nOcrelizumab 300mg  Billed $9,310.00  Paid $0.00\nAdjustment CO-27: Expenses incurred after coverage terminated."),
    "D-04": ("Pharmacy fax", "FAX from specialty pharmacy, 2026-12-11\nRe: P-1003 (M. Okafor, 555-0103)\nDelivery attempt failed. Address on file at pharmacy: 221 Cedar Lane. Please confirm with patient."),
    "D-05": ("Payer remittance advice", "REMITTANCE ADVICE 2026-11-20\nClaim CLM-47001  Patient P-1005 (L. Haddad, ph 555-0105)\nElexacaftor  Billed $22,040.00  Paid $0.00\nAdjustment CO-197: Precertification/authorization absent."),
    "D-06": ("Scanned page", "R3M1TT@NCE  ADV1CE  2O26-12-1?\n#### P-1### ( ?. ?????? )\nAdju5tment C0-1?? : ?????? ab5ent\n[page 2 of 3 missing]"),
}


def extract(text: str) -> dict:
    pid = re.search(r"\bP-\d{4}\b", text)
    code = re.search(r"\bCO-(\d{1,3})\b", text)
    amount = re.search(r"\$([\d,]+\.\d{2})", text)
    claim = re.search(r"\bCLM-\d+\b", text)
    fields = {
        "patient": pid.group() if pid else None,
        "carc": code.group(1) if code else None,
        "claim": claim.group() if claim else None,
        "billed": float(amount.group(1).replace(",", "")) if amount else None,
        "keyword": "address" if re.search(r"\baddress\b", text, re.I) and re.search(r"deliver", text, re.I) else None,
    }
    fields["claimed_cause"] = CARC[fields["carc"]][0] if fields["carc"] in CARC else ("address mismatch" if fields["keyword"] else None)
    found = sum(v is not None for k, v in fields.items() if k in ("patient", "claimed_cause"))
    fields["confidence"] = {2: "high", 1: "low"}.get(found, "none")
    return fields
