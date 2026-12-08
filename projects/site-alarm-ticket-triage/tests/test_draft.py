from alarmdesk.correlate import correlate
from alarmdesk.data import build_feed
from alarmdesk.draft import template, validate


def _ups():
    alarms, _ = build_feed(0)
    return next(i for i in correlate(alarms)["incidents"] if i["key"] == "iad1|ups-a|on_battery")


def test_template_passes_its_own_validator():
    inc = _ups()
    assert validate(inc, template(inc)["body"]) is None


def test_validator_rejects_wrong_equipment_numbers_and_missing_names():
    inc = _ups()
    assert "does not name" in validate(inc, "Something is wrong at iad1.")
    assert "number" in validate(inc, "iad1 ups-a down, 47 racks hot.")
    assert "not part of this incident" in validate(inc, "iad1 ups-a down; check pdu-c1.")
    assert "does not name site" in validate(inc, "ups-a on battery.")
