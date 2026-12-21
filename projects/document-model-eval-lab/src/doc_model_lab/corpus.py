"""Synthetic lending-document corpus. No real documents: class cues, distractors and scan noise are sampled."""

from __future__ import annotations

import random

CLASSES = [
    "pay_stub",
    "w2",
    "bank_statement",
    "tax_return",
    "appraisal",
    "title_commitment",
    "promissory_note",
    "insurance_declaration",
]

SHARED = {
    "pay_stub": ["gross", "pay", "net", "pay", "earnings", "deductions", "period", "hours", "rate", "ytd"],
    "w2": ["wages", "employer", "employee", "withholding", "box", "social", "medicare", "federal", "tax", "statement"],
    "bank_statement": [
        "balance",
        "deposits",
        "withdrawals",
        "statement",
        "account",
        "checking",
        "ending",
        "beginning",
        "transfer",
    ],
    "tax_return": [
        "income",
        "adjusted",
        "deduction",
        "refund",
        "filing",
        "return",
        "schedule",
        "taxable",
        "dependents",
    ],
    "appraisal": [
        "property",
        "value",
        "comparable",
        "sales",
        "square",
        "condition",
        "neighborhood",
        "appraiser",
        "market",
    ],
    "title_commitment": [
        "title",
        "lien",
        "easement",
        "vesting",
        "commitment",
        "encumbrance",
        "parcel",
        "insured",
        "policy",
    ],
    "promissory_note": [
        "borrower",
        "promise",
        "pay",
        "principal",
        "interest",
        "installment",
        "maturity",
        "default",
        "note",
    ],
    "insurance_declaration": [
        "coverage",
        "premium",
        "policy",
        "deductible",
        "dwelling",
        "insured",
        "effective",
        "liability",
        "declarations",
    ],
}
DOMAIN = {
    "pay_stub": [
        "biweekly",
        "paystub",
        "earnings-code",
        "overtime",
        "regular-hrs",
        "pto-accrual",
        "401k-contrib",
        "direct-dep",
    ],
    "w2": ["w-2", "box12", "box14", "ein", "employer-id", "wage-tip-comp", "state-wages", "local-wages", "copy-b"],
    "bank_statement": [
        "ach-credit",
        "overdraft",
        "nsf",
        "avg-daily-balance",
        "statement-cycle",
        "eod-balance",
        "wire-in",
        "service-fee",
    ],
    "tax_return": ["1040", "schedule-c", "schedule-e", "agi", "1099-int", "form-8879", "qbi-deduction", "amended"],
    "appraisal": ["uad", "urar", "adjustment-grid", "gla", "cost-approach", "effective-age", "subject-photos", "1004"],
    "title_commitment": [
        "schedule-b",
        "exception",
        "alta",
        "legal-description",
        "chain-of-title",
        "requirements-c",
        "plat",
        "grantor",
    ],
    "promissory_note": [
        "adjustable-rate",
        "rate-cap",
        "late-charge",
        "prepayment-penalty",
        "note-holder",
        "allonge",
        "balloon",
    ],
    "insurance_declaration": [
        "dwelling-a",
        "other-structures",
        "loss-of-use",
        "wind-hail",
        "mortgagee-clause",
        "flood-zone",
        "ho-3",
    ],
}
SIBLING = {
    "pay_stub": "w2",
    "w2": "pay_stub",
    "bank_statement": "tax_return",
    "tax_return": "bank_statement",
    "appraisal": "title_commitment",
    "title_commitment": "appraisal",
    "promissory_note": "insurance_declaration",
    "insurance_declaration": "promissory_note",
}
COMMON = [
    "page",
    "date",
    "name",
    "address",
    "number",
    "total",
    "amount",
    "signature",
    "sign",
    "see",
    "below",
    "above",
    "form",
    "please",
    "copy",
    "original",
    "customer",
    "reference",
    "type",
    "code",
    "section",
    "line",
    "summary",
    "detail",
    "information",
    "report",
    "account",
    "period",
    "month",
    "year",
    "county",
    "state",
    "city",
    "zip",
    "phone",
    "email",
    "notice",
    "received",
    "processed",
    "document",
]


def _noise(tok: str, rng: random.Random, rate: float) -> str:
    if len(tok) < 4 or rng.random() > rate * 6:
        return tok
    i = rng.randrange(len(tok))
    sub = rng.choice("aeilot01rnmhc")
    return tok[:i] + sub + tok[i + 1 :]


def make_doc(label: str, rng: random.Random, domain: bool = True, scanned: bool = False) -> str:
    toks = [t for t in SHARED[label] if rng.random() < 0.45]
    if domain:
        toks += [t for t in DOMAIN[label] if rng.random() < 0.5]
    if rng.random() < 0.25:
        toks += rng.sample(SHARED[SIBLING[label]], 2)
    toks += [rng.choice(COMMON) for _ in range(rng.randint(18, 34))]
    rng.shuffle(toks)
    if scanned:
        toks = [_noise(t, rng, 0.06) for t in toks]
    return " ".join(toks)


def make_set(
    n: int, seed: int, domain: bool = True, scanned_share: float = 0.0
) -> tuple[list[str], list[int], list[bool]]:
    rng = random.Random(seed)
    texts, ys, scanned = [], [], []
    for i in range(n):
        y = i % len(CLASSES)
        s = rng.random() < scanned_share
        texts.append(make_doc(CLASSES[y], rng, domain, s))
        ys.append(y)
        scanned.append(s)
    order = list(range(n))
    rng.shuffle(order)
    return [texts[i] for i in order], [ys[i] for i in order], [scanned[i] for i in order]
