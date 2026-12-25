"""The amounts here were worked out by hand from the message lists, not copied from a run."""
import random

import pytest

from airledger.ledger import resolve
from airledger.store import Store


def station(tz="America/New_York", name="S1", rev=1):
    return {"kind": "station", "station": name, "revision": rev, "tz": tz}


def line(name="L1", rev=1, rate=100, spots=5, start="18:00", end="20:00", first="2026-10-29", last="2026-10-29", on="S1"):
    return {"kind": "line", "line": name, "revision": rev, "station": on, "creative": "A", "first": first, "last": last,
            "from": start, "to": end, "rate": rate, "spots": spots}


def log(*times, rev=1, date="2026-10-29", on="S1"):
    return {"kind": "log", "station": on, "date": date, "revision": rev, "spots": [[t, "A"] for t in times]}


def seen(at, id=None, on="S1"):
    return {"kind": "detection", "id": id or at, "station": on, "at": at, "creative": "A"}


def ledger(*messages, rule="revision"):
    store = Store(":memory:")
    w = store.open()
    for m in messages:
        store.deliver(w, m)
    return resolve(*store.winners(w, rule=rule))


def test_one_airing_seen_twice_is_paid_once():
    s = ledger(station(), line(), log("18:12:00"), seen("2026-10-29T22:13:30Z"))
    assert (s.total, s.spots) == (10000, 1)
    assert s.airings[0].proof == "both"


def test_before_the_log_a_detection_counts_and_after_it_the_log_decides():
    before = ledger(station(), line(), seen("2026-10-29T22:12:00Z"), seen("2026-10-29T22:40:00Z"))
    assert before.total == 20000 and before.holds[0]["why"] == "no log" and before.holds[0]["cents"] == 20000
    after = ledger(station(), line(), seen("2026-10-29T22:12:00Z"), seen("2026-10-29T22:40:00Z"), log("18:12:00"))
    assert after.total == 10000 and after.holds == []
    assert sorted(a.proof for a in after.airings) == ["both", "not in log"]


def test_two_monitors_reporting_one_airing_count_once_before_the_log():
    s = ledger(station(), line(), seen("2026-10-29T22:12:00Z"), seen("2026-10-29T22:12:09Z", "other"))
    assert s.total == 10000


def test_pairing_finds_the_most_pairs_not_the_nearest_first():
    # 18:10 is nearest to 18:09, but that leaves 18:07 and 18:12 five minutes apart and unpaired.
    s = ledger(station(), line(), log("18:09:00", "18:12:00"), seen("2026-10-29T22:07:00Z"), seen("2026-10-29T22:10:00Z"))
    assert [a.proof for a in s.airings] == ["both", "both"]


def test_the_highest_revision_wins_in_whatever_order_it_comes():
    r1, r2 = log("18:12", "18:40"), log("18:12", rev=2)
    assert ledger(station(), line(), r1, r2).total == 10000
    assert ledger(station(), line(), r2, r1).total == 10000
    assert ledger(station(), line(), r2, r1, rule="arrival").total == 20000


def test_a_redelivered_old_revision_does_not_come_back():
    r1, r2 = log("18:12", "18:40"), log("18:12", rev=2)
    assert ledger(station(), line(), r1, r2, r1).total == 10000
    assert ledger(station(), line(), r1, r2, r1, rule="arrival").total == 20000


def test_two_files_with_one_revision_number_hold_the_day_until_a_newer_one():
    r1, r2, other = log("18:12"), log("18:12", "18:40", rev=2), log("18:55", rev=2)
    s = ledger(station(), line(), r1, r2, other)
    assert s.total == 10000 and [h["why"] for h in s.holds] == ["conflict"]
    done = ledger(station(), line(), r1, r2, other, log("18:12", "18:40", rev=3))
    assert done.total == 20000 and done.holds == []


def test_a_conflict_with_nothing_older_falls_back_to_detections():
    s = ledger(station(), line(), log("18:12"), log("18:40"), seen("2026-10-29T22:12:00Z"))
    assert s.total == 10000 and s.airings[0].proof == "no log yet"
    assert [h["why"] for h in s.holds] == ["conflict"]


def test_the_narrow_line_is_filled_first_and_gives_way_when_that_places_one_more():
    prime, rotator = line("PRIME", rate=900, spots=1), line("ROT", rate=100, spots=1, start="06:00", end="30:00")
    s = ledger(station(), prime, rotator, log("18:12"))
    assert s.total == 90000
    # 18:40 fits both and takes LATE. 19:00 fits only LATE, so 18:40 has to move to DAY.
    late, day = line("LATE", rate=300, spots=1, start="18:30", end="20:00"), line("DAY", rate=200, spots=1, start="06:00", end="18:50")
    s = ledger(station(), late, day, log("18:40", "19:00"))
    assert s.total == 50000


def test_a_spot_on_the_edge_of_the_broadcast_day_still_pairs():
    morning = line(start="06:00", end="09:00", first="2026-10-28", last="2026-10-29")
    s = ledger(station(), morning, log(date="2026-10-28"), log("06:00:30"), seen("2026-10-29T09:59:40Z"))
    assert [a.proof for a in s.airings] == ["both"] and s.total == 10000


def test_more_airings_than_ordered_cost_nothing():
    s = ledger(station(), line(spots=1), log("18:12", "18:40"))
    assert s.total == 10000 and s.airings[1].line is None


def test_the_night_the_clocks_go_back_has_two_half_past_ones():
    night = line(first="2026-10-31", last="2026-10-31", start="20:00", end="29:00")
    s = ledger(station(), night, log("25:30:00", "25:30:20", date="2026-10-31"),
               seen("2026-11-01T05:30:00Z"), seen("2026-11-01T06:30:20Z"))
    assert [a.proof for a in s.airings] == ["both", "both"] and s.total == 20000
    before_the_log = ledger(station(), night, seen("2026-11-01T05:30:00Z"), seen("2026-11-01T06:30:05Z"))
    assert before_the_log.total == 20000


def test_a_station_without_a_time_zone_holds():
    s = ledger(line(), seen("2026-10-29T22:12:00Z"))
    assert s.total == 0 and s.holds[0]["why"] == "no time zone"


def test_a_cancelled_line_asks_for_no_log():
    assert ledger(station(), line(), line(rev=2, spots=0)).holds == []


def test_no_order_of_delivery_changes_the_result():
    messages = [station(), station("America/Chicago", rev=2), line(), line(rev=2, rate=70), line("ROT", start="06:00", end="30:00"),
                log("17:12"), log("17:12", "18:40", rev=2), log("18:55", rev=2), log("18:12", "18:40", rev=3),
                seen("2026-10-29T23:12:00Z"), seen("2026-10-29T23:41:00Z"), seen("2026-10-29T23:41:00Z", "x")]
    first = ledger(*messages)
    rng = random.Random(1)
    for _ in range(100):
        mixed = messages + rng.sample(messages, 4)
        rng.shuffle(mixed)
        assert ledger(*mixed).fingerprint == first.fingerprint
    assert first.total == 14000


@pytest.mark.parametrize("n", [1, 2])
def test_a_reused_detection_id_counts_for_neither(n):
    s = ledger(station(), line(), *[seen(f"2026-10-29T22:{12 + i * 9}:00Z", "same") for i in range(n)])
    assert s.total == (10000 if n == 1 else 0)
