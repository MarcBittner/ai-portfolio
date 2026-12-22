"""Made-up partner data."""

H = "claim_id|line|version|action|member_id|service_date|setting|paid"


def _file(header: str, rows: list[str], count: int | None = None) -> str:
    return "\n".join([header, *rows, f"TRAILER|{len(rows) if count is None else count}"]) + "\n"


ROSTER = _file("member_id|practice", ["M100|Lakeside Primary Care", "M101|Lakeside Primary Care", "M102|Hillcrest Family Medicine", "M103|Hillcrest Family Medicine"])
LATE_ROSTER = _file("member_id|practice", ["M104|Lakeside Primary Care"])
CLAIMS_ROWS = [
    "C1|1|1|original|M100|2026-11-03|office|142.50",
    "C2|1|1|original|M101|2026-11-05|emergency|1210.00",
    "C3|1|1|original|M102|2026-11-09|inpatient|8450.00",
    "C4|1|1|original|M103|2026-11-12|outpatient|380.25",
    "C5|1|1|original|M104|2026-11-14|office|96.00",
]

FILES = {
    "roster": ("roster_202611.txt", "Member roster (who belongs to which practice)", ROSTER),
    "claims": ("claims_20261115.txt", "Claims file: one member is not on the roster yet", _file(H, CLAIMS_ROWS)),
    "truncated": ("claims_20261122.txt", "Claims file cut off in transfer", _file(H, ["C6|1|1|original|M100|2026-11-18|office|88.00"], count=3)),
    "drift": ("claims_20261129.txt", "Partner renamed a column", _file(H.replace("paid", "paid_amt"), ["C7|1|1|original|M100|2026-11-25|office|88.00"])),
    "late_roster": ("roster_202611_addendum.txt", "Roster addendum naming the missing member", LATE_ROSTER),
}

EVENTS = {
    "adjust": ("evt-901", "Adjustment: claim C3 repriced (version 3)", {"claim_id": "C3", "line": 1, "version": 3, "action": "adjust", "member_id": "M102", "service_date": "2026-11-09", "setting": "inpatient", "paid": 7900.00}),
    "stale": ("evt-887", "Older version 2 of C3 arriving late", {"claim_id": "C3", "line": 1, "version": 2, "action": "adjust", "member_id": "M102", "service_date": "2026-11-09", "setting": "inpatient", "paid": 8100.00}),
    "cancel": ("evt-902", "Cancellation of claim C4", {"claim_id": "C4", "line": 1, "version": 2, "action": "cancel", "member_id": "M103", "service_date": "2026-11-12", "setting": "outpatient", "paid": 380.25}),
    "poison": ("evt-903", "A care setting the consumer does not know", {"claim_id": "C8", "line": 1, "version": 1, "action": "original", "member_id": "M100", "service_date": "2026-11-20", "setting": "telehealth", "paid": 60}),
}
