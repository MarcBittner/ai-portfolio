import time

from buttonmove import data, turns
from buttonmove.clock import HOUR, at
from buttonmove.data import HELP, STORY, event, recorded_day
from buttonmove.door import Table, play
from buttonmove.report import compare, pair

MOVE = at(2027, 1, 2, 18)


def small(events, **extra):
    day = {"start": MOVE, "end": MOVE + 20 * HOUR, "open": [], "events": events,
           "buttons": [{"account": a, "last_report": MOVE - HOUR} for a in ("0001", "0002")]}
    return dict(day, **extra)


def alarms(result, desk, code=HELP):
    return [a for a in getattr(result, desk).alarms if a.code == code]


def test_one_press_sent_three_times_is_one_alarm_and_two_presses_are_two_in_one_call():
    e = event(MOVE + 60, "0001", HELP, 7)
    result = play(small([e, dict(e, t=MOVE + 80), dict(e, t=MOVE + 105, way="mobile"),
                         event(MOVE + 110, "0001", HELP, 8)]), {"mode": 3})
    assert len(alarms(result, "old")) == len(alarms(result, "new")) == 2
    assert result.calls() == [("0001", 2)]


def test_the_number_after_9999_is_a_new_message():
    result = play(small([event(MOVE + 60, "0001", HELP, 9999), event(MOVE + 90, "0001", HELP, 1)]), {"mode": 3})
    assert len(alarms(result, "new")) == 2


def test_pairing_by_time_alone_would_hide_a_loss():
    result = play(small([event(MOVE + 60, "0001", HELP, 1), event(MOVE + 62, "0002", HELP, 1)]), {"mode": 3})
    old = [alarms(result, "old")[0]]
    new = [alarms(result, "new")[1]]
    assert abs(old[0].opened - new[0].opened) <= 5
    pairs, extra = pair(old, new)
    assert pairs == [(old[0], None)] and extra == new


def test_a_damaged_message_is_refused_and_the_second_copy_counts():
    e = event(MOVE + 60, "0001", HELP, 7)
    result = play(small([dict(e, damaged=True), dict(e, t=MOVE + 70)]), {"mode": 3})
    assert result.refused == 1 and len(alarms(result, "old")) == 1
    assert [r[10:13] for r in result.replies] == [b"NAK", b"ACK"]


def test_only_the_desk_in_charge_rings():
    result = play(small([event(MOVE + 60, "0001", HELP, 7)]), {"mode": 3})
    assert [(r.desk, r.alarm.account) for r in result.rings] == [("new", "0001")]


def test_when_the_shared_table_cannot_be_reached_both_desks_ring():
    table = Table()
    table.db.close()
    result = play(small([event(MOVE + 60, "0001", HELP, 7)]), {"mode": 3}, table=table)
    assert sorted(r.desk for r in result.rings) == ["new", "old"]


def test_an_alarm_stays_with_the_system_that_opened_it():
    result = play(small([event(MOVE + 60, "0001", HELP, 7)]), {"mode": 3}, turn=MOVE + HOUR)
    assert [r.desk for r in result.rings] == ["new"]


def walter(choice):
    result = play(recorded_day(), {"mode": choice})
    story = compare(result)
    old = next(a for a in result.old.alarms if a.account == STORY)
    new = [a.opened for a in result.new.alarms if a.account == STORY]
    return old.opened, new, story


def test_the_silent_button_never_rings_late_or_on_time():
    sunday = at(2027, 1, 3, 7, 40)
    old, new, c = walter(1)
    assert (old, new) == (sunday, []) and [a.account for a in c["lost"]] == [STORY]
    old, new, c = walter(2)
    assert new == [at(2027, 1, 3, 18)] and not c["lost"] and [o.account for o, _ in c["late"]] == [STORY]
    old, new, c = walter(3)
    assert new == [sunday] and not c["lost"] and not c["late"] and not c["extra"]


def test_without_the_replay_the_ten_minutes_would_cost_calls():
    assert compare(play(recorded_day(), {"mode": 3, "no_replay": True}))["extra"]


def test_way_back_leaves_no_alarm_alone_and_is_saved_with_its_input(tmp_path):
    path = tmp_path / "turns.json"
    saved = turns.build(path)
    assert saved["input_sha256"] == turns.input_sha256()
    for choice in ("1", "2", "3"):
        rows = saved["turns"][choice]
        assert len(rows) == 120
        assert sum(r["left_alone"] for r in rows) == 0
    assert turns.load(path) == saved
    path.write_text(path.read_text().replace(saved["input_sha256"], "0" * 64))
    assert turns.load(path)["input_sha256"] == turns.input_sha256()


def test_one_play_of_the_day_takes_under_two_seconds():
    day = recorded_day()
    assert len(day["buttons"]) == 600 and day["end"] - day["start"] == 30 * HOUR
    start = time.perf_counter()
    compare(play(day, {"mode": 3}))
    assert time.perf_counter() - start < 2


def test_the_day_is_the_same_every_time():
    first = data.recorded_day()
    data.recorded_day.cache_clear()
    assert data.recorded_day() == first
