"""Types are built from small months so that every figure can be checked by hand."""
import pytest
from helpers import at, case, terms

from slaaudit.clock import rule
from slaaudit.plan import Settings, decide
from slaaudit.records import Event

DAY = 0  # Tuesday 10:00 in New York
NIGHT = 12 * 60  # 22:00 the same day


def build(name, count, late=(), contained=None, benign_told=0, start=DAY, severity="high", asset_class="laptop"):
    """`late`: minutes to the phone call for each incident; `contained`: minutes from the call to containment."""
    out = []
    for i in range(count):
        c = case(severity, id=f"{name}{i}", alert_type=name, asset_class=asset_class)
        told = late[i] if i < len(late) else (20 if i < len(late) + benign_told else None)
        log = [(0, "siem", "alert_fired", ""), (1, "provider", "analyst_started", "")]
        if told is not None:
            log.append((told, "provider", "escalated", "phone"))
        if i < len(late):
            log.append((told + (contained or 10), "us", "contained", ""))
        else:
            log.append((30, "provider", "closed", "benign"))
        out.append((c, [Event(c.id, at(start + m), by, e, d) for m, by, e, d in log]))
    return out


def advice(*types, contract=None, **settings):
    contract = contract or terms()
    pairs = [p for t in types for p in t]
    rows = decide({c.id: c for c, _ in pairs}, [rule(c, log, contract) for c, log in pairs], contract,
                  Settings(**settings))
    return {r["alert_type"]: r for r in rows["types"]}


def test_noise_needs_enough_quiet_cases():
    # With no incident in n cases the true rate can still be 1 - 0.05^(1/n): 20.6% for 13, 19.3% for 14.
    assert advice(build("Quiet", 13, severity="low"))["Quiet"]["advice"] == "keep"
    assert advice(build("Quiet", 14, severity="low"))["Quiet"]["advice"] == "stop"
    assert advice(build("Quiet", 13, severity="low"), noise_ceiling_percent=25)["Quiet"]["advice"] == "stop"


def test_one_incident_or_a_critical_alert_is_never_noise():
    assert advice(build("Quiet", 30, late=[20]))["Quiet"]["advice"] != "stop"
    assert advice(build("Quiet", 30, severity="critical"))["Quiet"]["advice"] != "stop"


def test_waiting_for_our_approval_is_fixed_by_letting_them_contain():
    name = "Infostealer on a laptop"
    r = advice(build(name, 4, late=[20, 20], contained=150, benign_told=1))[name]
    # Two incidents, 150 minutes each, against 5 minutes to isolate.
    assert (r["advice"], r["saves"], r["our_late"]) == ("contain", 290, 180)
    r = advice(build(name, 6, late=[20, 20], contained=150, benign_told=3), false_containments=2)[name]
    assert r["advice"] == "keep"
    assert "3 " in next(o for o in r["options"] if o["key"] == "contain")["why"]


def test_a_protected_asset_is_never_contained_for_us():
    name = "Suspicious process on a server"
    r = advice(build(name, 3, late=[20], contained=300, asset_class="server"))[name]
    assert r["advice"] == "keep" and not next(o for o in r["options"] if o["key"] == "contain")["allowed"]


def test_late_provider_is_taken_back_when_hours_allow():
    # 8 cases of 45 minutes are 6 hours a month, 1.4 a week. The incident waited 160 against 60.
    late = build("Late", 8, late=[160])
    assert (advice(late, hours_per_week=2)["Late"]["advice"], advice(late, hours_per_week=2)["Late"]["saves"]) == \
        ("take_back", 100)
    assert advice(late, hours_per_week=1)["Late"]["advice"] == "correct"
    assert advice(late, hours_per_week=1, automation_percent=50)["Late"]["advice"] == "take_back"


def test_a_night_incident_needs_night_cover():
    late = build("Late", 8, late=[160], start=NIGHT)
    assert advice(late, hours_per_week=10)["Late"]["advice"] == "correct"
    assert advice(late, hours_per_week=10, after_hours_cover=True)["Late"]["advice"] == "take_back"


def test_scarce_hours_go_where_they_recover_most():
    # Hours for 12 cases: A (10 cases, 100 min) or B and C together (6 + 6 cases, 70 + 70 min).
    types = build("A", 10, late=[160]), build("B", 6, late=[130]), build("C", 6, late=[130])
    r = advice(*types, hours_per_week=12 * 45 / 60 / (52 / 12) + 0.01)
    assert [r[k]["advice"] for k in "ABC"] == ["correct", "take_back", "take_back"]


@pytest.mark.parametrize("bad", [{"hours_per_week": -1}, {"hours_per_week": float("nan")}, {"automation_percent": 101},
                                 {"minutes_per_case": 0}])
def test_impossible_settings_are_refused(bad):
    with pytest.raises(ValueError):
        Settings(**bad)


def test_an_incident_we_cannot_time_still_keeps_the_type_open():
    # The provider's log is missing for one case, but we closed it as an incident ourselves.
    quiet = build("Quiet", 20, severity="low")
    c = case("low", id="Hole", alert_type="Quiet")
    hole = [(c, [Event(c.id, at(0), "siem", "alert_fired"), Event(c.id, at(90), "us", "closed", "incident")])]
    r = advice(quiet, hole)["Quiet"]
    assert r["advice"] != "stop" and "1 of 21" in next(o for o in r["options"] if o["key"] == "stop")["why"]


def test_a_case_raised_to_critical_counts_as_critical():
    quiet = build("Quiet", 20, severity="low")
    c, log = quiet[0]
    quiet[0] = (c, [*log, Event(c.id, at(5), "provider", "severity_changed", "critical")])
    assert advice(quiet)["Quiet"]["advice"] != "stop"
