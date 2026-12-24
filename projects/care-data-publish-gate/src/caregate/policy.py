"""Who may see which patient fields. The one place the data API decides it."""

import hashlib

from caregate import feeds

ROLES = ["care_advocate", "analyst", "product"]
SMALL_CELL = 5


class Refused(Exception):
    pass


def _caseload(published: dict) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for row in published["advocate_caseload"]:
        out.setdefault(row["patient_id"], []).append(row)
    return out


def patients(published: dict, role: str, advocate_id: str | None = None) -> list[dict]:
    if role not in ROLES:
        raise Refused("send an X-Role header: care_advocate, analyst or product")
    cases = _caseload(published)

    if role == "care_advocate":
        if advocate_id not in feeds.ADVOCATES:
            raise Refused("an advocate only reads their own caseload: send X-Advocate-Id")
        out = []
        for p in published["dim_patient"]:
            mine = [c for c in cases.get(p["patient_id"], []) if c["advocate_id"] == advocate_id]
            if mine:
                out.append(
                    {
                        "patient_id": p["patient_id"],
                        "full_name": p["full_name"],
                        "phone": p["phone"],
                        "state": p["state"],
                        "visits_completed": mine[0]["visits_completed"],
                        "visits_scheduled": mine[0]["visits_scheduled"],
                        "last_visit_date": mine[0]["last_visit_date"].isoformat(),
                    }
                )
        return out

    if role == "analyst":
        return [
            {
                "patient_key": hashlib.sha256(p["patient_id"].encode()).hexdigest()[:12],
                "birth_year": p["birth_date"].year,
                "state": p["state"],
                "visits_completed": sum(c["visits_completed"] for c in cases.get(p["patient_id"], [])),
            }
            for p in published["dim_patient"]
        ]

    totals: dict[str, int] = {}
    for p in published["dim_patient"]:
        totals[p["state"]] = totals.get(p["state"], 0) + 1
    return [{"state": s, "patients": n if n >= SMALL_CELL else f"under {SMALL_CELL}"} for s, n in sorted(totals.items())]
