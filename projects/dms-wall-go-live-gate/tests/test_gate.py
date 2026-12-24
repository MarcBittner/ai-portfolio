import pytest
from firm import firm

from wallgate.bundle import parse
from wallgate.gate import Limits, duration, report, trace


def rules(files, limits=None):
    r = report(parse(files), limits or Limits())
    return r["verdict"]["state"], [g["id"] for g in r["gates"] if not g["ok"]]


def test_clean_firm_goes_live():
    assert rules(firm()) == ("go", [])


def test_missing_access_is_judged_against_the_tolerance():
    # Allowed: D-1 for ann and bob, D-2 for ann and bob. The failed D-2 loses 2 of 4.
    f = firm(index=[("D-2,ready", "D-2,failed")])
    assert rules(f, Limits(missing_pct=49)) != ("go", [])
    assert rules(f, Limits(missing_pct=50)) == ("go", [])


def test_one_breach_holds_the_launch_whatever_the_tolerance():
    f = firm(index=[("public,,g:SCREEN,", "public,,,")])
    state, failed = rules(f, Limits(missing_pct=100))
    assert state == "part" and failed == ["breach", "timing"]
    r = report(parse(f), Limits())
    assert r["verdict"]["hold"] == ["WS-1"]


def test_no_part_launch_with_less_than_half_of_the_documents():
    f = firm(index=[("public,,g:SCREEN,", "public,,,")],
             security=[("", "D-3,document,WS-1,Third,inherit,\nD-4,document,WS-1,Fourth,inherit,\n")])
    f["index.csv"] += "D-3,ready,public,,,,2026-03-02T00:00:00Z\nD-4,ready,public,,,,2026-03-02T00:00:00Z\n"
    assert rules(f)[0] == "hold"


def test_slow_permission_sync_holds_a_firm_that_is_clean_today():
    f = firm(connector=[('_hours": 4', '_hours": 24')])
    assert rules(f) == ("hold", ["timing"])
    assert [s["fix"] for s in report(parse(f), Limits())["plan"]] == ["wall_interval"]


def test_limit_shorter_than_one_pass_has_no_repair_and_names_the_rate_needed():
    r = report(parse(firm()), Limits(wall_hours=2))
    timing = next(g for g in r["gates"] if g["id"] == "timing")
    assert not timing["ok"] and "150 requests a minute" in timing["detail"] and r["plan"] == []


@pytest.mark.parametrize("change, words", [
    ({"groups": [("SCREEN,g:LATERALS\n", "")]}, "SCREEN bars or admits people in WS-1"),
    ({"index": [("", "D-77,ready,public,,,,2026-03-02T00:00:00Z\n")]}, "D-77"),
    ({"accounts": [("", "ghost@firm.example,ann,active\n")]}, "ghost@firm.example"),
])
def test_gaps_in_the_exports_never_pass_as_go(change, words):
    r = report(parse(firm(**change)), Limits())
    gap = next(g for g in r["gates"] if g["id"] == "exports")
    assert r["verdict"]["state"] != "go" and not gap["ok"] and words in gap["detail"]


@pytest.mark.parametrize("change, words, repair", [
    # Bob's login acts for ann. Both may open the same two documents, so nothing looks wrong today.
    ({"accounts": [("bob@firm.example,bob", "bob@firm.example,ann")]}, "The login of bob acts for ann", "rematch"),
    # SCREEN is copied in full, but the next copy would lose cat again.
    ({"connector": [('"expand_nested_groups": true', '"expand_nested_groups": false')]}, "W-1 relies on SCREEN",
     "expand_groups"),
])
def test_faults_that_no_document_shows_yet_hold_the_launch(change, words, repair):
    r = report(parse(firm(**change)), Limits())
    assert r["totals"]["breach"] == 0 and [g["id"] for g in r["gates"] if not g["ok"]] == ["exports"]
    assert words in r["gates"][3]["detail"] and [s["fix"] for s in r["plan"]] == [repair]


def test_empty_launch_is_not_a_pass():
    f = firm(connector=[('"WS-1", "WS-2"', "")])
    f["index.csv"] = f["index.csv"].splitlines()[0] + "\n"
    assert rules(f)[0] == "hold"


def test_wall_in_the_future_is_noted_not_applied():
    r = report(parse(firm(walls=[("2026-03-01", "2026-04-01")], index=[("g:SCREEN", "")])), Limits())
    assert r["verdict"]["state"] == "go" and "W-1 on WS-1 starts on 2026-04-01" in r["notes"][0]


def test_trace_shows_the_first_step_where_the_sides_part():
    f = firm(connector=[('"expand_nested_groups": true', '"expand_nested_groups": false')],
             library_groups=[("SCREEN,cat\n", "")])
    t = trace(parse(f), "cat", "D-1")
    assert [s["step"] for s in t["steps"] if not s["ok"]] == ["Groups that matter here", "Answer"]
    groups = t["steps"][1]
    assert groups["dms"] == "In SCREEN through LATERALS"
    assert ("groups.csv", "SCREEN,g:LATERALS") in groups["rows"] and ("groups.csv", "LATERALS,u:cat") in groups["rows"]
    assert t["steps"][-1]["library"] == "Finds it: default security is public"


def test_a_wall_the_library_has_missed_for_too_long_fails_the_timing_rule():
    # W-1 began 14 hours before the export and is not in the copy. The setting still says 4 hours.
    f = firm(walls=[("2026-03-01T00", "2026-03-02T10")], index=[("g:SCREEN", "")])
    late = next(g for g in report(parse(f), Limits(wall_hours=13))["gates"] if g["id"] == "timing")
    assert not late["ok"] and "W-1 began 14 hours before this export" in late["detail"]
    assert next(g for g in report(parse(f), Limits(wall_hours=14))["gates"] if g["id"] == "timing")["ok"]


def test_a_late_wall_that_bars_nobody_yet_still_has_a_repair():
    # Cat cannot open WS-2 anyway, so no document shows that the library missed W-2.
    r = report(parse(firm(walls=[("", "W-2,WS-2,exclude,u:cat,2026-03-01T00:00:00Z\n")])), Limits())
    assert r["totals"]["breach"] == 0 and [g["id"] for g in r["gates"] if not g["ok"]] == ["timing"]
    assert [s["fix"] for s in r["plan"]] == ["permission_sync"]


@pytest.mark.parametrize("change", [
    # In the queue with a copy from before the wall: a breach as soon as it is indexed.
    {"index": [("D-1,ready,public,,g:SCREEN", "D-1,pending,public,,")]},
    # Not read yet, and the library does not know that cat is screened.
    {"index": [("D-1,ready,public,,g:SCREEN,,2026-03-02T00:00:00Z\n", "")], "library_groups": [("SCREEN,cat\n", "")]},
])
def test_a_document_on_its_way_that_would_open_a_breach_holds_the_launch(change):
    r = report(parse(firm(**change)), Limits(missing_pct=100, wall_hours=100))
    gap = next(g for g in r["gates"] if g["id"] == "exports")
    assert r["totals"]["breach"] == 0 and r["verdict"]["state"] != "go" and not gap["ok"]
    assert "1 document that is not searchable yet would open to 1 person the DMS bars" in gap["detail"]
    assert "permission_sync" in [s["fix"] for s in r["plan"]]


def test_the_order_of_entries_in_a_copy_is_no_difference():
    f = firm(index=[("g:DEAL=read; u:svc=read", "u:svc=read; g:DEAL=read")])
    assert all(s["ok"] for s in trace(parse(f), "ann", "D-2")["steps"])


def test_short_times_read_as_words():
    assert [duration(h) for h in (0.001, 1 / 60, 0.5, 1, 15.67)] == [
        "less than a minute", "1 minute", "30 minutes", "1 hour", "15.7 hours"]
