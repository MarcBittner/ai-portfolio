from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import make_samples

NY = ZoneInfo("America/New_York")


def at(text):
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def test_committed_files_are_what_the_script_writes():
    for name, text in make_samples.build().items():
        assert (make_samples.OUT / name).read_text() == text, name


def test_one_old_invoice_by_hand():
    # 2 November local: 1,500 + 400 -> 2,000. 30 November 23:30 local: 90 -> 1,000. The copy of e1 is not counted.
    events = [
        ("e1", "A", at("2026-11-02T15:00"), at("2026-11-02T15:05"), 1500),
        ("e1", "A", at("2026-11-02T15:00"), at("2026-11-02T15:09"), 1500),
        ("e2", "A", at("2026-11-02T18:00"), at("2026-11-02T18:05"), 400),
        ("e3", "A", at("2026-12-01T04:20"), at("2026-12-01T04:30"), 90),
        ("e4", "A", at("2026-12-01T04:20"), at("2026-12-01T05:30"), 5000),
    ]
    row = ("A", "2026-11-16", 300, 10, 0, "S", 0)
    assert make_samples.billed_units(events, NY, (2026, 11), False) == 3000
    # 15 of 30 days of 300.00, and 3 x 1.20 less 10%
    assert make_samples.old_total(row, events, NY, (2026, 11)) == 15000 + 324
