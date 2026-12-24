"""Invented partner feeds, and the ways a nightly file goes wrong."""

import random
from datetime import date, timedelta

TONIGHT = date(2026, 3, 18)
LAST_GOOD = TONIGHT - timedelta(days=1)

CONTRACT = {
    "patients": ["patient_id", "full_name", "birth_date", "phone", "member_id", "state"],
    "visits": ["visit_id", "patient_id", "advocate_id", "visit_date", "status", "minutes", "note"],
}

ADVOCATES = {"A1": "Rosa M.", "A2": "Devon K.", "A3": "Priya S.", "A4": "Marcus T."}

BATCHES = {
    "clean": ("Clean night", "Both files arrive as agreed."),
    "resent": ("File sent twice", "The partner appends a second copy of some visits."),
    "renamed": ("Column renamed", "The patient file sends member_number instead of member_id."),
    "stale": ("Yesterday's file again", "No visit is newer than the last load."),
    "truncated": ("Half a file", "The visit file is cut off part way."),
    "orphans": ("Unknown patients", "Visits arrive for patients who are not in the patient file."),
    "identifiers": ("SSN typed into a note", "A free-text visit note carries a social security number."),
}

NOTES = [
    "Helped appeal a denied MRI claim.",
    "Booked follow-up with cardiology.",
    "Reviewed medication list with patient.",
    "Found an in-network physical therapist.",
    "Left a voicemail about the referral.",
]
FIRST = ["Ana", "Ben", "Carla", "Dmitri", "Elena", "Farid", "Grace", "Hank", "Imani", "Jon", "Kira", "Luis"]
LAST = ["Alvarez", "Brooks", "Chen", "Dunn", "Ellis", "Ford", "Gupta", "Hale", "Ito", "Jensen"]
STATES = ["CA", "TX", "NY", "FL"]


def _patients() -> list[dict]:
    rng = random.Random(7)
    return [
        {
            "patient_id": f"P{n:03d}",
            "full_name": f"{rng.choice(FIRST)} {rng.choice(LAST)}",
            "birth_date": date(rng.randint(1941, 2001), rng.randint(1, 12), rng.randint(1, 28)).isoformat(),
            "phone": f"555-01{n:02d}",
            "member_id": f"MBR{100000 + n * 37}",
            "state": rng.choice(STATES),
        }
        for n in range(1, 41)
    ]


def _visits(batch_date: date) -> list[dict]:
    """Fourteen days of history ending on batch_date; a visit keeps its id from one night to the next."""
    rows = []
    for back in range(13, -1, -1):
        day = batch_date - timedelta(days=back)
        rng = random.Random(day.toordinal())
        for n in range(9):
            patient = rng.randint(1, 40)
            rows.append(
                {
                    "visit_id": f"V{day:%m%d}-{n}",
                    "patient_id": f"P{patient:03d}",
                    "advocate_id": f"A{patient % len(ADVOCATES) + 1}",
                    "visit_date": day.isoformat(),
                    "status": "scheduled" if n == 8 else "cancelled" if n == 7 else "completed",
                    "minutes": rng.choice([15, 30, 45, 60]),
                    "note": rng.choice(NOTES),
                }
            )
    return rows


def build(batch: str, note: str = "", batch_date: date = TONIGHT) -> dict:
    if batch not in BATCHES:
        raise KeyError(batch)
    patients = _patients()
    visits = _visits(LAST_GOOD if batch == "stale" else batch_date)
    previous = len(_visits(batch_date - timedelta(days=1)))
    if batch == "resent":
        visits += [dict(v) for v in visits[-12:]]
    elif batch == "renamed":
        patients = [{("member_number" if k == "member_id" else k): v for k, v in p.items()} for p in patients]
    elif batch == "truncated":
        visits = visits[len(visits) // 2 :]
    elif batch == "orphans":
        for n, visit in enumerate(visits[-3:]):
            visit["patient_id"] = f"P9{n:02d}"
    elif batch == "identifiers":
        visits[-1]["note"] = "Patient read out SSN 000-12-3456 to confirm coverage."
    if note:
        visits[-2]["note"] = note
    return {"patients": patients, "visits": visits, "batch_date": batch_date, "previous_visits": previous}
