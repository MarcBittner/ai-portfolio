"""Invented client documents. Training and test sets draw on different wording, so a score is not a lookup."""

import random

LABELS = ["invoice", "purchase_order", "contract", "claim", "support_request"]

TRAIN = {
    "invoice": [
        "Invoice {n} for services rendered", "Please remit payment of ${amt}", "Amount due ${amt} by {date}",
        "Bill to: {org}", "Subtotal ${amt} plus tax", "Payment terms net 30", "Line items billed for {month}",
        "Make checks payable to {org}",
    ],
    "purchase_order": [
        "Purchase order {n}", "Please supply {qty} units of {item}", "Ship to {org} by {date}",
        "We authorize the order of {qty} {item}", "PO total ${amt}", "Deliver to our receiving dock",
        "Quote reference {n} accepted, send goods", "Vendor: {org}",
    ],
    "contract": [
        "This agreement is made between {org} and {org2}", "The term of this agreement is {qty} months",
        "Either party may terminate with 30 days notice", "Confidential information shall not be disclosed",
        "Governing law and jurisdiction", "Fees of ${amt} are payable as set out in Schedule A",
        "Signed by the authorised representatives", "The supplier warrants that the services",
    ],
    "claim": [
        "Claim {n} under policy {n2}", "Date of loss {date}", "The insured reports damage to {item}",
        "Estimated repair cost ${amt}", "Please review for coverage", "Deductible applies to this loss",
        "Police report attached", "Claimant statement: water entered the office",
    ],
    "support_request": [
        "Ticket: cannot log in to the portal", "The export button returns an error", "Since {date} the sync fails",
        "Please help, our team is blocked", "Steps to reproduce", "Error message appears after upload",
        "Can you reset access for a user", "The dashboard is very slow today",
    ],
}

TEST = {
    "invoice": [
        "Statement of charges {n}", "Kindly settle the balance of ${amt}", "Total now payable: ${amt}",
        "Charged to the account of {org}", "Tax and subtotal are shown below", "Remittance advice enclosed",
        "Hours billed during {month}", "Overdue after {date}",
    ],
    "purchase_order": [
        "Order form {n}", "We would like to buy {qty} x {item}", "Goods must arrive before {date}",
        "Procurement has approved this order", "Order value ${amt}", "Send the shipment to {org}",
        "Unit price as quoted", "Do not ship partial quantities",
    ],
    "contract": [
        "Master services agreement between {org} and {org2}", "This arrangement lasts {qty} months",
        "A party may end it on written notice", "Each side keeps the other's information secret",
        "Disputes are heard in the courts of the state", "Amount due under each statement of work ${amt}",
        "Indemnification and limitation of liability", "Executed by both parties on {date}",
    ],
    "claim": [
        "Notice of loss {n}", "Policy number {n2}", "Our {item} was damaged on {date}",
        "We ask the insurer to reimburse ${amt}", "Adjuster visit requested", "Photos of the damage enclosed",
        "Theft reported to local police", "Coverage under our business policy",
    ],
    "support_request": [
        "Nobody on the team can sign in", "Uploading a file crashes the page", "Reports stopped refreshing on {date}",
        "Urgent: integration broken", "We see a 500 response from the API", "How do I add a new user",
        "The app freezes when exporting", "Invoice screen will not load for us",
    ],
}

SHARED = [
    "Reference {n}", "Contact {name} at {email}", "Phone {phone}", "Regards, {name}", "Date {date}",
    "Please see the attached file", "Thank you for your business", "Total ${amt}",
]

ORGS = ["Larkfield Logistics", "Bramble Dental", "Orrery Labs", "Kestrel Freight", "Vantage Bakery"]
NAMES = ["R. Okafor", "M. Lindqvist", "T. Arana", "J. Peralta", "S. Huang"]
ITEMS = ["laptops", "pallet racks", "monitors", "label printers", "office chairs"]
MONTHS = ["March", "April", "June", "September"]
OCR_SWAPS = {"o": "0", "l": "1", "i": "1", "e": "c", "s": "5", "a": "o", "m": "rn"}


def _fill(line: str, rng: random.Random) -> str:
    return line.format(
        n=f"{rng.randint(1000, 9999)}", n2=f"P-{rng.randint(10000, 99999)}", amt=f"{rng.randint(90, 48000):,}",
        date=f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}", org=rng.choice(ORGS),
        org2=rng.choice(ORGS), qty=rng.randint(2, 40), item=rng.choice(ITEMS), month=rng.choice(MONTHS),
        name=rng.choice(NAMES), email=f"ops{rng.randint(1, 99)}@example.com",
        phone=f"+1 555 01{rng.randint(10, 99)} {rng.randint(1000, 9999)}",
    )


def scan_noise(text: str, rate: float, rng: random.Random) -> str:
    return "".join(OCR_SWAPS[c] if c in OCR_SWAPS and rng.random() < rate else c for c in text)


def _document(pool: dict, label: str, rng: random.Random, noise: float) -> str:
    lines = rng.sample(pool[label], rng.randint(2, 3)) + rng.sample(SHARED, 2)
    if rng.random() < 0.3:
        other = rng.choice([x for x in LABELS if x != label])
        lines.append(rng.choice(pool[other]))
    rng.shuffle(lines)
    return scan_noise("\n".join(_fill(x, rng) for x in lines), noise, rng)


def train_set(per_label: int = 60, noise: float = 0.0, seed: int = 7) -> list[dict]:
    rng = random.Random(seed)
    return [{"id": f"TR-{label}-{i}", "label": label, "text": _document(TRAIN, label, rng, noise)}
            for label in LABELS for i in range(per_label)]


def test_set(per_label: int = 40, seed: int = 99) -> list[dict]:
    """A third of the test documents look like poor scans; half the wording mixes in familiar lines."""
    rng = random.Random(seed)
    mixed = {k: TEST[k] + TRAIN[k][:4] for k in LABELS}
    out = []
    for label in LABELS:
        for i in range(per_label):
            noise = 0.18 if i % 3 == 0 else 0.0
            out.append({"id": f"DOC-{label[:3].upper()}-{i:02d}", "label": label, "scan": noise > 0,
                        "text": _document(mixed, label, rng, noise)})
    return out
