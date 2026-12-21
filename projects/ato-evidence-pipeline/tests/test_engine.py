import datetime as dt

from atoep import draft, engine
from atoep.library import CHECKS, SNAPSHOTS

D = dt.date(2026, 12, 21)


def test_missing_field_fails():
    c = CHECKS[0]
    assert not engine.passes(c, {})


def test_selftest_every_check_discriminates():
    for r in engine.selftest():
        assert r["good_passes"] and r["bad_fails"] and r["missing_fails"], r


def test_current_snapshot_blocks_and_not_ready():
    r = engine.new_run("current", D)
    assert r["gate"]["exit_code"] == 1
    assert "A05 s3://claims-export" in r["gate"]["blockers"]
    assert r["readiness"]["label"].startswith("Not ready")


def test_hardened_ships_with_poam():
    r = engine.new_run("hardened", D)
    assert r["gate"]["exit_code"] == 0
    assert [i["check"] for i in r["poam"]] == ["A10"]
    assert r["readiness"]["label"].startswith("Ready to submit with a POA&M")


def test_poam_dates_follow_severity():
    r = engine.new_run("current", D)
    by = {i["check"]: i for i in r["poam"]}
    assert by["A05"]["scheduled_completion"] == "2027-01-20"
    assert by["A08"]["scheduled_completion"] == "2027-03-21"
    assert r["poam"][0]["severity"] == "high"


def test_pr_snapshot_blocks_three_resources():
    r = engine.new_run("pr", D)
    assert len(r["gate"]["blockers"]) >= 3
    assert "exit code 1" in engine.gate_log(r)


def test_control_status_partial():
    r = engine.new_run("current", D)
    assert r["controls"]["SC-28"]["status"] == "partially implemented"
    assert r["controls"]["AU-12"]["status"] == "not implemented"


def test_every_snapshot_runs():
    for k in SNAPSHOTS:
        assert engine.new_run(k, D)["results"]


def test_verifier():
    ctl = engine.new_run("current", D)["controls"]["SC-28"]
    good = "SC-28 is partially implemented; 1 of 3 checks pass and s3://claims-export fails A06."
    assert draft.verify(ctl, good) is None
    assert draft.verify(ctl, "SC-28 is partially implemented and every bucket is fine") == "overstates"
    assert draft.verify(ctl, "SC-28 is partially implemented, 99 checks pass, s3://claims-export fails") == "uses a figure that is not in the facts"
    assert draft.verify(ctl, "SC-28 is partially implemented") == "drops a failing resource"
    assert draft.verify(ctl, "It is partially implemented, s3://claims-export fails") == "does not name the control"
