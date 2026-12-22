"""Invented provider deliveries. Days are day numbers so the SQL stays identical on both engines."""

from datetime import date, timedelta

EPOCH = date(2026, 1, 1)
FIELDS = ["practice_address", "phone", "specialty", "license_status", "accepting_patients"]
SOURCES = {
    "state_board": "State license board",
    "registry": "National provider registry",
    "plan_roster": "Health plan roster",
    "attestation": "Provider self-attestation",
}
LOADS = [340, 341, 342]

# field -> [(source, max_age_days)], best first
DEFAULT_RULES = {
    "practice_address": [("attestation", 120), ("plan_roster", 90), ("registry", 3650), ("state_board", 3650)],
    "phone": [("attestation", 120), ("plan_roster", 90), ("registry", 3650)],
    "specialty": [("state_board", 3650), ("attestation", 365), ("registry", 3650), ("plan_roster", 365)],
    "license_status": [("state_board", 45), ("attestation", 90), ("registry", 3650)],
    "accepting_patients": [("attestation", 90), ("plan_roster", 60)],
}


def luhn_ok(npi: str) -> bool:
    """NPI check digit (CMS): Luhn over the number prefixed with 80840."""
    if len(npi) != 10 or not npi.isdigit():
        return False
    total = 0
    for i, ch in enumerate(reversed("80840" + npi)):
        n = int(ch) * (2 if i % 2 else 1)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


def make_npi(stem: str) -> str:
    return next(stem + str(d) for d in range(10) if luhn_ok(stem + str(d)))


PROVIDERS = [
    (make_npi("155500001"), "Dr. Avery Quill", "Cardiology", "14 Harbor Rd, Portsmouth NH", "603-555-0141"),
    (make_npi("155500002"), "Dr. Rowan Ibarra", "Family Medicine", "220 Mesa St, Las Cruces NM", "575-555-0118"),
    (make_npi("155500003"), "Dr. Linden Okafor", "Dermatology", "8 Orchard Ln, Kent OH", "330-555-0172"),
    (make_npi("155500004"), "Dr. Sage Moreau", "Pediatrics", "91 Cannery Way, Astoria OR", "503-555-0126"),
    (make_npi("155500005"), "Dr. Ellis Tanaka", "Internal Medicine", "5 Foundry Sq, Troy NY", "518-555-0193"),
    (make_npi("155500006"), "Dr. Marlow Singh", "Psychiatry", "77 Alder Ave, Boise ID", "208-555-0164"),
]


def day_text(day: int) -> str:
    return (EPOCH + timedelta(days=day)).isoformat()


def _row(load_day, source, file_name, row_num, npi, observed_day, values):
    return [
        {"load_day": load_day, "source": source, "file_name": file_name, "row_num": row_num, "npi": npi,
         "observed_day": observed_day, "field": f, "value": values.get(f, "")}
        for f in FIELDS
    ]


def deliveries() -> list[dict]:
    rows: list[dict] = []

    def add(load_day, source, records):
        name = f"{source}_{day_text(load_day)}.csv"
        for i, (npi, observed, values) in enumerate(records, start=2):
            rows.extend(_row(load_day, source, name, i, npi, observed, values))

    board, registry, roster, attest = [], [], [], []
    for i, (npi, _, specialty, address, phone) in enumerate(PROVIDERS):
        board.append((npi, 336 - i, {"specialty": specialty, "license_status": "Active", "practice_address": address}))
        registry.append((npi, 120 + i, {"specialty": specialty, "practice_address": address, "phone": phone,
                                        "license_status": "Active"}))
        roster.append((npi, 320 + i, {"specialty": specialty, "practice_address": f"Suite {200 + i}, {address}",
                                      "phone": phone[:-1] + "9", "accepting_patients": "Yes"}))
        # attestations 0 and 3 are old enough to lose to the roster
        attest.append((npi, 150 if i in (0, 3) else 300 + i, {"specialty": specialty, "practice_address": address,
                                                              "phone": phone, "accepting_patients": "No" if i == 2 else "Yes"}))
    add(340, "state_board", board)
    add(340, "registry", registry)
    add(340, "plan_roster", roster)
    add(340, "attestation", attest)

    ibarra, okafor, tanaka = PROVIDERS[1], PROVIDERS[2], PROVIDERS[4]
    add(341, "state_board", [(ibarra[0], 341, {"license_status": "Suspended", "specialty": ibarra[2]})])
    add(341, "attestation", [(okafor[0], 341, {"practice_address": "300 River Park Dr, Kent OH", "phone": "330-555-0188",
                                               "accepting_patients": "Yes"})])
    add(341, "plan_roster", [(tanaka[0], 341, {"practice_address": "40 Congress St, Albany NY", "phone": "518-555-0107"})])

    # Day 342: the vendor file arrives with shifted columns and truncated identifiers.
    bad = []
    for i, (npi, _, specialty, _address, phone) in enumerate(PROVIDERS):
        bad.append((npi[:-1] if i % 2 else npi, 342, {"specialty": phone, "practice_address": specialty,
                                                        "phone": "" if i % 3 else "000-000-0000"}))
    add(342, "plan_roster", bad)
    add(342, "attestation", [(PROVIDERS[5][0], 342, {"practice_address": "12 Summit Ct, Boise ID", "phone": "208-555-0111"})])
    return rows
