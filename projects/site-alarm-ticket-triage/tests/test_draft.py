from alarmdesk.correlate import correlate
from alarmdesk.data import build_feed
from alarmdesk.draft import template, validate


def _ups():
    alarms, _ = build_feed(0)
    return next(i for i in correlate(alarms)["incidents"] if i["key"] == "iad1|ups-a|on_battery")


def test_template_passes_its_own_validator():
    inc = _ups()
    assert validate(inc, template(inc)["body"]) is None


def test_validator_rejects_numbers_foreign_equipment_and_empty():
    inc = _ups()
    assert validate(inc, "Mains power is out and the UPS is carrying the load.") is None
    assert "number" in validate(inc, "47 racks are hot.")
    assert "not part of this incident" in validate(inc, "Check pdu-c1 as well.")
    assert validate(inc, "  ") == "empty or too long"
