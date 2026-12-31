"""Three made-up programs. Each source system names its columns its own way; a staging query maps it to one model."""

from datetime import date, timedelta

LOAD_DATE = date(2026, 12, 30)
MODEL = ("app_id", "person_id", "office_id", "submitted_on", "decided_on", "status", "fee")
STATUSES = ("received", "in_review", "approved", "denied")

# office_id, office_name, region, is_current
OFFICES = [
    ("N1", "North", "Upper", 1), ("S1", "South", "Lower", 1), ("E1", "East", "Upper", 1),
    ("N1", "North Annex", "Upper", 0), ("S1", "South Hall", "Lower", 0),
]

PROGRAMS = {
    "renewals": {"name": "Benefit renewals", "table": "raw_renewals", "max_age_days": 3, "prefix": "R",
                 "columns": ("renewal_no", "member_ref", "office", "received_date", "closed_date", "state", "fee_usd")},
    "permits": {"name": "Food permits", "table": "raw_permits", "max_age_days": 3, "prefix": "P",
                "columns": ("permit_id", "owner_id", "office_code", "filed_on", "ruled_on", "permit_status", "charge")},
    "grants": {"name": "Small grants", "table": "raw_grants", "max_age_days": 7, "prefix": "G",
               "columns": ("case_key", "applicant_key", "region_office", "opened", "decision", "stage", "fee_amount")},
}

_FEES = (0, 25, 40, 60)


def _day(back: int) -> str:
    return (LOAD_DATE - timedelta(days=back)).isoformat()


def _rows(prefix: str, count: int, newest_back: int) -> list[list]:
    out = []
    for i in range(count):
        back = newest_back + (count - 1 - i)
        status = STATUSES[i % 4]
        decided = _day(max(back - 2, 0)) if status in ("approved", "denied") else None
        if decided and decided < _day(back):
            decided = _day(back)
        out.append([f"{prefix}-{1001 + i}", f"M{500 + i}", ("N1", "S1", "E1")[i % 3],
                    _day(back), decided, status, _FEES[i % 4]])
    return out


def raw_rows(program: str) -> list[list]:
    if program == "renewals":
        return _rows("R", 24, 1)
    if program == "permits":
        rows = _rows("P", 18, 1)
        rows[4][5] = "on hold"
        rows[10][4] = _day(25)
        rows[13][2] = "W9"
        return rows
    rows = _rows("G", 15, 12)
    rows[6][1] = None
    return rows


BASE_SQL = {
    key: "SELECT " + ",\n       ".join(f"{c} AS {m}" for c, m in zip(p["columns"], MODEL, strict=True))
         + f"\nFROM {p['table']}"
    for key, p in PROGRAMS.items()
}


def _joined(program: str, join: str, on_extra: str = "") -> str:
    cols = PROGRAMS[program]["columns"]
    select = ",\n       ".join(f"r.{c} AS {m}" for c, m in zip(cols, MODEL, strict=True))
    return (f"SELECT {select},\n       o.region AS region\nFROM {PROGRAMS[program]['table']} AS r\n"
            f"{join} offices AS o ON o.office_id = r.{cols[2]}{on_extra}")


CHANGES = {
    "region_history": {"title": "Add the office region to the model", "join": "LEFT JOIN", "extra": "",
                       "says": "Small change: join the office table and pick up the region."},
    "region_inner": {"title": "Add the region and drop unmatched offices", "join": "JOIN",
                     "extra": " AND o.is_current = 1",
                     "says": "Tidy-up: keep only applications whose office we know."},
    "region_current": {"title": "Add the region from the current office row", "join": "LEFT JOIN",
                       "extra": " AND o.is_current = 1",
                       "says": "Join only the current office row and keep every application."},
}


def change_sql(program: str, change: str) -> str:
    c = CHANGES[change]
    return _joined(program, c["join"], c["extra"])
