"""The move itself: counted from the pictures, not by the part that chose the frames."""

import ast
import inspect

import pytest

from clocktimer import checks, counter, mover, run


@pytest.mark.parametrize("when", ["now", "break"])
def test_a_move_in_time_loses_nothing(when):
    r = run.press(when)
    assert (r["went_in"], r["came_out"], r["missing"], r["twice"]) == (480, 480, 0, 0)
    assert r["longest_gap_ms"] < 16.9
    assert "480 frames went in, 480 came out. None missing, none shown twice." in r["sentence"]
    assert "Without the switch viewers would have seen it from 8:28 PM." in r["sentence"]


def test_half_time_is_too_late_and_says_from_when_and_how_many():
    r = run.press("halftime")
    assert r["missing"] > 18000
    assert r["sentence"].startswith("Too late. From 8:28 PM the picture broke up, then stood still.")
    assert f"{r['missing']:,} frames were gone" in r["sentence"]


def test_the_move_crosses_a_full_minute_where_time_code_skips():
    r = run.press("break")  # 8:21:00, a minute that skips two numbers
    assert (r["missing"], r["twice"]) == (0, 0)


def test_the_counter_says_so_when_the_mover_drops_a_frame(monkeypatch):
    real = mover.take_main
    monkeypatch.setattr(mover, "take_main", lambda *a: real(*a)[:-1])
    r = run.press("break")
    assert (r["missing"], r["twice"]) == (1, 0)


def test_the_counter_says_so_when_the_mover_shows_a_frame_twice(monkeypatch):
    real = mover.take_main
    monkeypatch.setattr(mover, "take_main", lambda *a: real(*a) + real(*a)[-1:])
    r = run.press("break")
    assert (r["missing"], r["twice"]) == (0, 1)


def test_the_counter_never_imports_the_mover():
    tree = ast.parse(inspect.getsource(counter))
    names = [a.name for n in ast.walk(tree) if isinstance(n, ast.Import | ast.ImportFrom) for a in n.names]
    modules = [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
    assert not any("mover" in x or "timecode" in x or x == "run" for x in names + modules)


def test_joining_by_the_stamps_picks_the_neighbour_frame():
    r = run.press("break")
    assert r["by_stamps"]["twice"] >= 1


def test_going_over_at_once_would_hold_a_picture_longer():
    r = run.press("break")
    assert r["gap_at_once_ms"] > 16.68 + 13
    assert r["longest_gap_ms"] <= 16.68 + 0.11 + 0.02


def test_the_order_is_in_common_clock_time_not_civil_time():
    r = run.press("break")
    body = r["order"]["request"]["body"]
    assert body["activation"]["mode"] == "activate_scheduled_absolute"
    seconds = int(body["activation"]["requested_time"].split(":")[0])
    assert seconds == 1799452800 + 20 * 3600 + 21 * 60 + 37  # 2027-01-09 is 1799452800 in Unix time
    assert r["order"]["response"]["status"] == 202
    assert r["order"]["active"]["sender_id"] == body["sender_id"]


def facts(**changes):
    same = [(i, bytes([i % 251])) for i in range(600)]
    base = dict(backup_status="Healthy", backup=same, main=same, main_lost=120.0, backup_lost=None)
    return base | changes


@pytest.mark.parametrize("changes, failed", [
    (dict(backup_status="Unhealthy"), "clock"),
    (dict(backup=[(i, bytes([i % 251])) for i in range(600) if i != 50]), "frames"),
    (dict(backup=[(i, b"other") for i in range(600)]), "source"),
    (dict(backup_lost=120.4), "together"),
])
def test_each_of_the_four_checks_can_fail(changes, failed):
    result = checks.check(**facts(**changes))
    assert [c["id"] for c in result if not c["ok"]] == [failed]
    assert checks.warning(result).startswith("Do not count on the backup. Repair first: ")


def test_a_healthy_backup_passes():
    assert checks.warning(checks.check(**facts())) == ""


def test_a_backup_on_the_same_failed_clock_is_not_switched_to():
    r = run.press("break", backup_lost=120.0)
    assert r["sentence"].startswith("Do not count on the backup.")
    assert r["switched"] is False and r["order"] is None


def test_a_switch_in_the_last_safe_minute_is_still_clean(monkeypatch):
    at = run.known()["last_safe"]
    monkeypatch.setattr(run, "moment", lambda evening, when: at)
    r = run.press("break")
    assert (r["missing"], r["twice"]) == (0, 0)
