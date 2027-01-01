from datetime import UTC, datetime

import pytest

from policy_rollout.schedule import CannotRead, read_quartz, timing

THURSDAY = datetime(2027, 1, 14, 16, 0, tzinfo=UTC)


def scheduled(expression, zone="UTC", **more):
    return timing({"schedule": {"quartz_cron_expression": expression, "timezone_id": zone, **more}}, THURSDAY)


@pytest.mark.parametrize(
    "expression, zone, first, in_a_day",
    [
        ("0 15 1 * * ?", "UTC", datetime(2027, 1, 15, 1, 15), 1),
        # five in the morning in Denver is noon in UTC in winter
        ("0 0 5 * * ?", "America/Denver", datetime(2027, 1, 15, 12, 0), 1),
        ("0 0/30 * * * ?", "UTC", datetime(2027, 1, 14, 16, 30), 48),
        ("0 0 0/6 * * ?", "UTC", datetime(2027, 1, 14, 18, 0), 4),
        # in Quartz Sunday is day 1
        ("0 0 3 ? * 1", "UTC", datetime(2027, 1, 17, 3, 0), 0),
        ("0 0 3 ? * MON-FRI", "UTC", datetime(2027, 1, 15, 3, 0), 1),
        ("0 0 3 ? * SAT-MON", "UTC", datetime(2027, 1, 16, 3, 0), 0),
        ("0 30 2 1 * ?", "UTC", datetime(2027, 2, 1, 2, 30), 0),
        # a start at the very moment of the apply still uses the old policy
        ("0 0 16 * * ?", "UTC", datetime(2027, 1, 15, 16, 0), 1),
    ],
)
def test_first_start_after_the_apply(expression, zone, first, in_a_day):
    got = scheduled(expression, zone)
    assert got.first == first.replace(tzinfo=UTC)
    assert got.in_a_day == in_a_day


def test_a_time_skipped_by_summer_time_does_not_start():
    quartz = read_quartz("0 30 2 * * ?", "America/Denver")
    days = quartz.starts(datetime(2027, 3, 13, 12, tzinfo=UTC), datetime(2027, 3, 16, 0, tzinfo=UTC))
    assert [d.day for d in days] == [15]


@pytest.mark.parametrize("bad", ["", "0 0 L * * ?", "0 0 3 L * ?", "0 61 * * * ?", "0 0 3 ? * 2#1", "0 0/0 * * * ?"])
def test_an_expression_it_cannot_read_is_said_to_be_so(bad):
    with pytest.raises(CannotRead):
        read_quartz(bad, "UTC")
    got = scheduled(bad)
    assert got.first is None and "cannot read" in got.words


def test_unknown_zone_and_path_are_refused():
    for zone in ("Mars/Base", "../../etc/passwd", ""):
        assert "cannot read" in scheduled("0 0 3 * * ?", zone).words


def test_paused_and_the_other_ways_to_start():
    assert scheduled("0 0 3 * * ?", pause_status="PAUSED").paused
    assert timing({"continuous": {}}, THURSDAY).words == "Runs all the time"
    assert timing({"trigger": {"pause_status": "PAUSED"}}, THURSDAY).paused
    assert not timing({}, THURSDAY).paused
