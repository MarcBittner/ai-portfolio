import pytest

from slaaudit import contract as contracts
from slaaudit.errors import InputError
from slaaudit.records import parse_cases, parse_events

CASES = "case,alert_type,severity,asset,asset_class,data,reported_triage,reported_escalate,reported_met\n"
EVENTS = "case,time,by,event,detail,reference,proof\n"


def test_reads_a_row():
    c = parse_cases(CASES + "A-1,Sign-in,High,u1,account,none,4,,yes\n")["A-1"]
    assert (c.severity, c.reported_escalate, c.reported_met) == ("high", None, True)


@pytest.mark.parametrize("row,message", [
    ("A-1,x,urgent,u,account,none,4,,yes", "line 2: severity"),
    ("A-1,x,high,u,account,none,soon,,yes", "line 2: reported_triage"),
    ("A-1,x,high,u,account,none,nan,,yes", "line 2: reported_triage"),
    ("A-1,x,high,u,account,none,4,,maybe", "line 2: reported_met"),
    ("A-1,x,high,u,account,none,4,,yes\nA-1,x,high,u,account,none,4,,yes", "line 3: case A-1 is listed twice"),
    ("", "no rows"),
])
def test_bad_cases_name_the_line(row, message):
    with pytest.raises(InputError, match=message):
        parse_cases(CASES + row + "\n")


@pytest.mark.parametrize("row,message", [
    ("A-1,2026-11-10T15:00:00,siem,alert_fired,,,", "line 2: time .* has no time zone"),
    ("A-1,yesterday,siem,alert_fired,,,", "line 2: time"),
    ("A-9,2026-11-10T15:00:00Z,siem,alert_fired,,,", "line 2: case A-9 is not in the monthly report"),
    ("A-1,2026-11-10T15:00:00Z,provider,contained,,,", "line 2: provider cannot record contained"),
    ("A-1,2026-11-10T15:00:00Z,provider,severity_changed,urgent,,", "line 2: detail"),
])
def test_bad_events_name_the_line(row, message):
    with pytest.raises(InputError, match=message):
        parse_events(EVENTS + row + "\n", {"A-1"})


def test_missing_column_is_named():
    with pytest.raises(InputError, match="asset_class"):
        parse_cases("case,alert_type,severity\nA,b,high\n")


def test_offsets_are_read_as_the_same_instant():
    e = parse_events(EVENTS + "A-1,2026-11-10T20:30:00+05:30,siem,alert_fired,,,\n", {"A-1"})[0]
    assert e.time.isoformat() == "2026-11-10T15:00:00+00:00"


@pytest.mark.parametrize("change,message", [
    (("monthly_fee: 38000", "monthly_fee: lots"), "monthly_fee"),
    (("monthly_fee: 38000", "monthly_fee: .nan"), "monthly_fee"),
    (("starts_at: alert_fired ", "starts_at: whenever "), "clock.starts_at"),
    (("America/New_York", "America/Nowhere"), "time_zone"),
    (("triage_minutes: 15", "triage_minutes: -1"), "severities.critical.triage_minutes"),
    (("08:00-18:00", "18:00-08:00"), "staffed_hours"),
    (("service: Managed", "service: [Managed"), "not valid YAML"),
    (("service: Managed detection and response", "a: &x [1]\nservice: *x"), "aliases"),
])
def test_a_broken_contract_names_the_field(change, message):
    text = contracts.sample_text()
    assert change[0] in text
    with pytest.raises(InputError, match=message):
        contracts.parse(text.replace(*change))
