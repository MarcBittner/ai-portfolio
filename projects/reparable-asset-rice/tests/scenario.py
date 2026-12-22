FEED = [
    ("M-100|SN-1001|IN_REPAIR|2026-06-29", "APPLIED"),
    ("M-100|SN-1001|IN_REPAIR|2026-06-29", "DUPLICATE"),
    ("M-101|SN-1003|REPAIRED|2026-06-29", "ILLEGAL_MOVE"),
    ("M-102|SN-1002|REPAIRED|2026-01-05", "OUT_OF_ORDER"),
    ("M-103|SN-9999|RECEIVED|2026-06-29", "UNKNOWN_SERIAL"),
    ("M-104|SN-1005|RETURNED|2026-02-30", "BAD_DATE"),
    ("M-105|SN-1005|RETURNED|2026-06-29", "APPLIED"),
    ("M-106|SN-1005|SCRAPPED|2026-06-29", "ILLEGAL_MOVE"),
    ("M-107|SN-1001", "BAD_LINE"),
    ("M-101|SN-1003|RECEIVED|2026-06-29", "APPLIED"),
]
REJECTED = {6: "DUPLICATE_SERIAL", 7: "UNKNOWN_VENDOR", 8: "UNKNOWN_STATUS", 9: "BAD_DATE"}


def run(store):
    store.convert()
    for line, expected in FEED:
        assert store.apply_feed(line) == expected, line
    return store.snapshot()


def check(snap):
    assert {r["row_no"]: r["reason"] for r in snap["rejected"]} == REJECTED
    assert len(snap["assets"]) == 5
    assert [(a["serial_no"], a["to_status"]) for a in snap["audit"]] == [
        ("SN-1001", "IN_REPAIR"),
        ("SN-1005", "RETURNED"),
        ("SN-1003", "RECEIVED"),
    ]
    assert [(o["serial_no"], o["days_over"]) for o in snap["overdue"]] == [("SN-1004", 82), ("SN-1001", 59)]
