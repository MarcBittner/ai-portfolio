from datetime import UTC, datetime

import pytest

from fixhold.errors import InputError
from fixhold.windows import Gate, Window

THURSDAY_0312 = datetime(2026, 11, 12, 3, 12, tzinfo=UTC)
APP = {"metadata": {"name": "case-api"}, "spec": {"destination": {"server": "https://k8s", "namespace": "cases"}}}


def window(kind, schedule, duration, **more):
    return Window({"kind": kind, "schedule": schedule, "duration": duration, "applications": ["*"], **more})


def gate(*windows):
    return Gate(list(windows), THURSDAY_0312, 86400)


def test_a_deny_window_that_began_yesterday_is_still_active():
    g = gate(window("deny", "0 22 * * 3", "8h"))
    assert not g.allows(0) and g.edges() == [168 * 60] and g.allows(168 * 60)


def test_an_allow_window_blocks_everything_outside_it():
    g = gate(window("allow", "0 9 * * 1-5", "1h30m"))
    assert not g.allows(0) and g.edges() == [348 * 60, 438 * 60]


def test_deny_beats_allow_and_manual_sync_needs_every_deny_to_agree():
    allow, strict = window("allow", "* * * * *", "1h"), window("deny", "0 3 * * *", "1h")
    lenient = window("deny", "0 3 * * *", "2h", manualSync=True)
    assert gate(allow).allows(0)
    assert not gate(allow, strict).allows(0)
    assert gate(allow, lenient).allows(0, manual=True) and not gate(allow, lenient).allows(0)
    assert not gate(lenient, strict).allows(0, manual=True)


def test_the_time_zone_counts():
    # 22:00 in New York on 11 November is 03:00 UTC on the 12th.
    assert not gate(window("deny", "0 22 * * *", "1h", timeZone="America/New_York")).allows(0)
    assert gate(window("deny", "0 22 * * *", "1h")).allows(0)


def test_selectors_are_ored_unless_and_is_set():
    both = {"applications": ["billing-*"], "namespaces": ["cases"]}
    raw = {"kind": "deny", "schedule": "0 3 * * *", "duration": "1h", **both}
    assert Window(raw).matches(APP)
    assert not Window(raw | {"andOperator": True}).matches(APP)
    assert not Window({"kind": "deny", "schedule": "0 3 * * *", "duration": "1h"}).matches(APP)


@pytest.mark.parametrize("bad", [
    ("deny", "0 25 * * *", "1h"), ("deny", "* * *", "1h"), ("deny", "0 3 * * *", "soon"), ("stop", "0 3 * * *", "1h")])
def test_a_window_that_cannot_be_read_is_an_error_not_a_guess(bad):
    with pytest.raises(InputError):
        window(*bad)
