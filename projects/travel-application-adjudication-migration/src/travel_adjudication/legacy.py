from datetime import date

from .models import LegacyRecord

AS_OF = date(2026, 12, 1)
FIRST = ["Maria", "Ravi", "Chen", "Amara", "Luis", "Hana", "Ivan", "Sofia", "Kofi", "Mei", "Omar", "Lena"]
LAST = ["Santos", "Patel", "Wang", "Okafor", "Garcia", "Kim", "Petrov", "Rossi", "Mensah", "Tan", "Haddad", "Meyer"]
COUNTRIES = ["BR", "IN", "CN", "NG", "MX", "KR", "RU", "IT"]
CLASSES = ["B2", "B1", "F1"]
BAD_DOB = {5: "00/00/0000", 11: "31/02/1990"}


def _dob(i: int) -> str:
    y, m, d = 1960 + (i * 7) % 40, 1 + i % 12, 1 + (i * 3) % 28
    if i in BAD_DOB:
        return BAD_DOB[i]
    return [f"{m:02d}/{d:02d}/{y}", f"{y}-{m:02d}-{d:02d}", f"{y}{m:02d}{d:02d}"][i % 3]


def _row(i: int) -> dict:
    first, last = FIRST[i % len(FIRST)], LAST[(i * 5) % len(LAST)]
    cls = CLASSES[i % 3]
    expiry = date(2027, 2, 10) if i % 7 == 2 else date(2031, 1 + i % 12, 15)
    return {
        "legacy_id": f"L{i + 1:04d}",
        "shard": "east" if i % 2 == 0 else "west",
        "name_raw": f"{last.upper()}, {first.upper()}" if i % 3 == 0 else f"{first} {last}",
        "dob_raw": _dob(i),
        "country": COUNTRIES[i % len(COUNTRIES)],
        "visa_class": cls,
        "status_code": "P" if i % 5 else "AD"[i % 2],
        "filed_raw": f"2026{10 + i % 2}{1 + i % 27:02d}",
        "passport_expiry_raw": expiry.isoformat(),
        "stay_days": 220 if (i % 9 == 4 and cls == "B2") else 30 + (i * 11) % 120,
        "prior_denials": 2 if i % 8 == 3 else 0,
        "sponsor": "N" if (cls == "F1" and i % 6 == 5) else "Y",
    }


def seed() -> None:
    LegacyRecord.objects.bulk_create([LegacyRecord(**_row(i)) for i in range(36)])


def simulate_writes() -> dict:
    """The old system keeps taking writes during the transition: status edits, a correction, new filings, a purge."""
    if LegacyRecord.objects.filter(legacy_id="L0037").exists():
        return {"applied": False, "note": "already applied; reset to run it again"}
    for lid, code in (("L0002", "A"), ("L0004", "D"), ("L0008", "A")):
        LegacyRecord.objects.filter(legacy_id=lid).update(status_code=code)
    LegacyRecord.objects.filter(legacy_id="L0010").update(stay_days=300)
    for i in (36, 37):
        LegacyRecord.objects.create(**_row(i))
    LegacyRecord.objects.filter(legacy_id="L0036").delete()
    return {"applied": True, "changed": ["L0002", "L0004", "L0008", "L0010"], "added": ["L0037", "L0038"],
            "deleted": ["L0036"]}
