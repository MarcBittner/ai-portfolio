import json

import pytest

from airledger import desk, sample
from airledger.store import MAX_DELIVERIES, Full, Store


@pytest.fixture
def store():
    return Store(":memory:")


def deliver(store, w, n=4):
    for i in range(n):
        desk.deliver_next(store, w, i)


def test_the_sample_adds_up_by_hand(store):
    # 4x850 + 8x140 + 3x220 + 4x1200 + 5x110 + 6x175 + 4x400 + 4x950 + 3x1600, then -1200+110, -4x70, +780.
    v = desk.view(store, desk.start(store))
    assert (v["base"]["cents"], v["base"]["spots"]) == (21780_00, 41)
    assert (v["now"]["cents"], v["now"]["spots"]) == (21190_00, 42)
    assert [s["cents"] for s in v["steps"]] == [0, -1090_00, -280_00, 780_00]
    assert v["base_recomputed"] is True


def test_an_old_revision_moves_nothing_here_and_950_dollars_with_last_write_wins(store):
    w = desk.start(store)
    deliver(store, w, 1)
    last = desk.view(store, w)["steps"][-1]
    assert (last["cents"], last["shortcut"]) == (0, 950_00)
    assert "Older than revision 2" in last["result"]


def test_the_hold_goes_comes_back_with_the_conflict_and_goes_with_the_new_revision(store):
    w = desk.start(store)
    held = [bool(desk.view(store, w)["holds"])]
    for i in range(4):
        desk.deliver_next(store, w, i)
        held.append(bool(desk.view(store, w)["holds"]))
    assert held == [True, True, False, True, False]
    v = desk.view(store, w)
    assert v["now"]["cents"] == 21190_00 and v["shortcut"] == 22140_00


def test_the_steps_add_up_to_the_difference_after_each_message(store):
    w = desk.start(store)
    for i in range(4):
        desk.deliver_next(store, w, i)
        v = desk.view(store, w)
        assert sum(s["cents"] for s in v["steps"]) == v["now"]["cents"] - v["base"]["cents"]
        assert all(sum(m["cents"] for m in s["moves"]) == s["cents"] for s in v["steps"])


def test_a_double_click_delivers_one_message(store):
    w = desk.start(store)
    desk.deliver_next(store, w, 0)
    desk.deliver_next(store, w, 0)
    assert desk.view(store, w)["queue"]["place"] == 1


def test_a_held_report_is_not_sent(store):
    w = desk.start(store)
    with pytest.raises(desk.Refused, match="On hold: KLO2"):
        desk.send(store, w, store.last(w))
    assert len(desk.view(store, w)["reports"]) == 1


def test_a_sent_report_stays_as_it_was_and_the_next_one_needs_a_change(store):
    w = desk.start(store)
    deliver(store, w)
    with pytest.raises(desk.Refused, match="New messages"):
        desk.send(store, w, store.last(w) - 1)
    desk.send(store, w, store.last(w))
    with pytest.raises(desk.Refused, match="Nothing"):
        desk.send(store, w, store.last(w))
    first = desk.view(store, w, 1)
    assert first["base"]["cents"] == 21780_00 and first["base_recomputed"] is True
    assert [r["cents"] for r in first["reports"]] == [21780_00, 21190_00]


def test_shuffled_and_repeated_deliveries_end_in_the_same_ledger(store):
    w = desk.start(store)
    deliver(store, w)
    r = desk.replay(store, w, 60)
    assert r["ledger"] == [{"cents": 21190_00, "orders": 60, "same": True}]
    assert len(r["shortcut"]) > 1 and sum(x["orders"] for x in r["shortcut"]) == 60


def test_a_browser_can_rebuild_its_workspace(store):
    w = desk.start(store)
    deliver(store, w)
    desk.send(store, w, store.last(w))
    desk.paste(store, w, json.dumps({**sample.QUEUE[3]["message"], "revision": 3, "spots": [["13:22", "LARK30A"]]}) + "\nnonsense")
    before = desk.view(store, w, 1)
    other = Store(":memory:")
    again = desk.start(other, "sample", before["history"])
    after = desk.view(other, again, 1)
    assert {**before, "id": ""} == {**after, "id": ""}
    assert after["now"]["cents"] == 19590_00 and after["refused"][-1]["reason"] == "not JSON"


def test_a_visitors_own_messages_make_a_first_report(store):
    w = desk.start(store, "empty")
    with pytest.raises(desk.Refused, match="no buy line"):
        desk.send(store, w, 0)
    rows = [{"kind": "station", "station": "S", "revision": 1, "tz": "America/Denver"},
            {"kind": "line", "line": "X", "revision": 1, "station": "S", "creative": "C", "first": "2026-01-05", "last": "2026-01-05",
             "from": "06:00", "to": "12:00", "rate": 12.5, "spots": 2},
            {"kind": "log", "station": "S", "date": "2026-01-05", "revision": 1, "spots": [["07:00", "C"], ["08:00", "C"], ["09:00", "C"]]}]
    out = desk.paste(store, w, "\n".join(map(json.dumps, rows)))
    assert out == {"filed": 3, "refused": []}
    desk.send(store, w, store.last(w))
    v = desk.view(store, w)
    assert v["now"]["cents"] == 2500 and v["current"] and any("no order has room" in q for q in v["questions"])


def test_too_much_is_refused_whole(store):
    w = desk.start(store)
    row = json.dumps(sample.QUEUE[0]["message"])
    with pytest.raises(Full):
        desk.paste(store, w, "\n".join([row] * (MAX_DELIVERIES + 1)))
    assert desk.view(store, w)["counts"]["deliveries"] == 85


def test_workspaces_do_not_see_each_other(store):
    a, b = desk.start(store), desk.start(store)
    deliver(store, a)
    assert desk.view(store, b)["counts"]["deliveries"] == 85
