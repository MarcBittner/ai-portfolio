"""Invented patients, pods and partner feeds."""

from dataclasses import dataclass, field

# The master patient index: the second source every incoming record is matched against.
INDEX = [
    {"pid": "P-01", "first": "Maria", "last": "Alvarez", "dob": "1981-03-04", "zip": "90026", "mrn": "H1001",
     "consent": True},
    {"pid": "P-02", "first": "James", "last": "Okafor", "dob": "1975-11-23", "zip": "60614", "mrn": "H1002",
     "consent": True},
    {"pid": "P-03", "first": "James", "last": "Okafor", "dob": "2003-07-09", "zip": "73301", "mrn": "H1003",
     "consent": False},
    {"pid": "P-04", "first": "Lin", "last": "Zhao-Bennett", "dob": "1990-01-15", "zip": "98101", "mrn": "H1004",
     "consent": True},
    {"pid": "P-05", "first": "Sofia", "last": "Marin", "dob": "1968-09-30", "zip": "33101", "mrn": "H1005",
     "consent": False},
    {"pid": "P-06", "first": "Devon", "last": "Price", "dob": "1954-05-12", "zip": "02139", "mrn": "H1006",
     "consent": True},
    {"pid": "P-07", "first": "Aisha", "last": "Rahman", "dob": "1999-12-01", "zip": "48201", "mrn": "H1007",
     "consent": True},
    {"pid": "P-08", "first": "Tomas", "last": "Novak", "dob": "1987-02-28", "zip": "80203", "mrn": "H1008",
     "consent": True},
]

CHART = {
    p["pid"]: {
        "diagnosis": dx, "service_date": sd, "member_id": f"MBR-{p['pid'][2:]}88",
        "clinical_note": "Visit note on file", "ssn_last4": s4,
    }
    for p, dx, sd, s4 in zip(
        INDEX,
        ["E11.9", "I10", "J45.20", "M54.50", "F41.1", "I25.10", "N39.0", "K21.9"],
        ["2026-10-02", "2026-09-18", "2026-11-05", "2026-10-21", "2026-08-30", "2026-11-12", "2026-09-02",
         "2026-10-09"],
        ["4411", "9022", "3187", "6650", "2094", "7713", "5528", "1369"],
    )
}


@dataclass(frozen=True)
class Pod:
    key: str
    name: str
    serves: str
    purpose: str
    # What the pod writes under the shared pattern: canonical field -> partner field, and a date format.
    mapping: dict
    date_format: str
    sends_purpose: bool
    # How the pod's own pipeline behaves today.
    own_match: str
    own_idempotent: bool
    own_filters_fields: bool
    own_logs_identifiers: bool
    records: list = field(default_factory=list)


def _feed(pod_mapping: dict, date_format: str, rows: list[tuple]) -> list[dict]:
    out = []
    for rid, first, last, dob, zip_code, mrn, fault in rows:
        y, m, d = dob.split("-")
        value = {"iso": dob, "us": f"{m}/{d}/{y}", "compact": f"{y}{m}{d}"}[date_format]
        canon = {"first": first, "last": last, "dob": value, "zip": zip_code, "mrn": mrn}
        rec = {pod_mapping[k]: v for k, v in canon.items()}
        rec["request_id"] = rid
        # Transport behaviour of the receiving partner, not part of the payload.
        rec["_fault"] = fault
        out.append(rec)
    return out


def _pod(key, name, serves, purpose, mapping, date_format, sends_purpose, own, rows) -> Pod:
    match, idem, filt, logs = own
    return Pod(key, name, serves, purpose, mapping, date_format, sends_purpose, match, idem, filt, logs,
               _feed(mapping, date_format, rows))


PODS = {
    p.key: p
    for p in [
        _pod(
            "release", "Release of information", "Providers answering record requests", "treatment",
            {"first": "given_name", "last": "family_name", "dob": "birth_date", "zip": "postal", "mrn": "chart_no"},
            "us", True, ("name_dob_text", False, False, False),
            [
                ("ROI-1", "Maria", "Alvarez", "1981-03-04", "90026", "H1001", None),
                ("ROI-2", "JAMES", "OKAFOR", "1975-11-23", "60614", "H1002", "ack_lost"),
                ("ROI-3", "Lin", "Zhao Bennett", "1990-01-15", "98101", "H1004", None),
                ("ROI-4", "Devon", "Price", "1954-05-12", "02139", "H1006", "ack_lost"),
                ("ROI-5", "Aisha", "Rahman", "1999-12-01", "48201", "H1007", None),
                ("ROI-6", "Tomas", "Novak", "1987-02-28", "80203", "H1008", "partner_down"),
            ],
        ),
        _pod(
            "claims", "Payer exchange", "Health plans checking claims", "payment",
            {"first": "FNAME", "last": "LNAME", "dob": "DOB", "zip": "ZIP", "mrn": "MRN"},
            "compact", False, ("mrn_only", True, False, True),
            [
                ("CLM-1", "Maria", "Alvarez", "1981-03-04", "90026", "H1001", None),
                ("CLM-2", "James", "Okafor", "1975-11-23", "60614", "H1003", None),
                ("CLM-3", "Sofia", "Marin", "1968-09-30", "33101", "H1005", None),
                ("CLM-4", "Devon", "Price", "1954-05-12", "02139", "H9999", None),
                ("CLM-5", "Tomas", "Novak", "1987-02-28", "80203", "H1008", "partner_down"),
                ("CLM-6", "Aisha", "Rahman", "1999-12-01", "48201", "H1007", None),
            ],
        ),
        _pod(
            "research", "Research data", "Life sciences study datasets", "research",
            {"first": "fn", "last": "ln", "dob": "born", "zip": "zip5", "mrn": "source_id"},
            "iso", True, ("name_only", True, False, True),
            [
                ("RES-1", "Maria", "Alvarez", "1981-03-04", "90026", "H1001", None),
                ("RES-2", "James", "Okafor", "2003-07-09", "73301", "H1003", None),
                ("RES-3", "Lin", "Zhao-Bennett", "1990-01-15", "98101", "H1004", None),
                ("RES-4", "Sofia", "Marin", "1968-09-30", "33101", "H1005", None),
                ("RES-5", "Devon", "Price", "1954-05-12", "02139", "H1006", "ack_lost"),
                ("RES-6", "Aisha", "Rahman", "1999-12-01", "48201", "H1007", None),
            ],
        ),
    ]
}
