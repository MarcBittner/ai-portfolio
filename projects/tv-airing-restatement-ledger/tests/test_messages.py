import json

import pytest

from airledger.messages import Bad, clock, parse

LOG = {"kind": "log", "station": "WQZ7", "date": "2026-10-29", "revision": 1, "spots": [["18:12", "A"], ["01:30:05", "B"]]}
DET = {"kind": "detection", "id": "d1", "station": "WQZ7", "at": "2026-10-29T18:12:00-04:00", "creative": "A"}
LINE = {"kind": "line", "line": "L1", "revision": 1, "station": "WQZ7", "creative": "A", "first": "2026-10-26",
        "last": "2026-10-30", "from": "18:00", "to": "20:00", "rate": 850, "spots": 5}


def test_after_midnight_belongs_to_the_day_before():
    assert parse(LOG).body["spots"] == [[18 * 3600 + 720, "A"], [25 * 3600 + 30 * 60 + 5, "B"]]
    assert clock(25 * 3600 + 30 * 60 + 5) == "25:30:05"


def test_the_same_facts_written_differently_are_the_same_message():
    turned = {**LOG, "spots": [["25:30:05", "B"], ["18:12:00", "A"]]}
    assert parse(turned).hash == parse(json.dumps(LOG)).hash
    assert parse({**DET, "at": "2026-10-29T22:12:00Z"}).hash == parse(DET).hash


def test_money_is_kept_in_cents():
    assert parse({**LINE, "rate": 19.99}).body["cents"] == 1999


@pytest.mark.parametrize("raw, words", [
    ("{", "not JSON"),
    ("[1]", "object"),
    ("[" * 5000, "not JSON"),
    ({"kind": "spot"}, "kind"),
    ({**DET, "at": "2026-10-29T18:12:00"}, "time zone"),
    ({**DET, "at": "0001-01-01T00:00:00+05:00"}, "year"),
    ({**DET, "id": ""}, "id"),
    ({**DET, "station": {"a": 1}}, "station"),
    ({**LOG, "revision": 0}, "revision"),
    ({**LOG, "revision": True}, "revision"),
    ({**LOG, "revision": 10**30}, "revision"),
    ({**LOG, "date": "29.10.2026"}, "date"),
    ({**LOG, "spots": [["30:00", "A"]]}, "30:00"),
    ({**LOG, "spots": [["18:61", "A"]]}, "18:61"),
    ({**LOG, "spots": "18:12"}, "spots"),
    ({**LINE, "rate": -5}, "rate"),
    ({**LINE, "rate": 1.005}, "rate"),
    ({**LINE, "rate": float("nan")}, "rate"),
    ({**LINE, "from": "20:00", "to": "18:00"}, "before"),
    ({**LINE, "last": "2026-10-01"}, "before"),
    ({**LINE, "last": "2029-10-01"}, "days"),
    ({"kind": "station", "station": "X", "revision": 1, "tz": "Mars/Base"}, "zone"),
    ({"kind": "station", "station": "X", "revision": 1, "tz": "../etc"}, "zone"),
])
def test_a_message_that_cannot_be_read_says_why(raw, words):
    with pytest.raises(Bad, match=words):
        parse(raw)
