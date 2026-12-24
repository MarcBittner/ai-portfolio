import pytest

from harnessmerge.room import Refused, Room

A, B = ("client-a", "harness"), ("client-b", "payload")
n = 0


def op(base, **kw):
    global n
    n += 1
    return {"id": f"op-{n:06d}", "base": base, **kw}


def wire(base, key, field, value):
    return op(base, kind="set", target="wire", key=key, field=field, value=value)


def load(base, key, value):
    return op(base, kind="set", target="node", key=key, field="power", value=value)


def test_edits_to_different_things_all_land_and_the_joint_failure_is_named():
    r = Room("r")
    r.land(*B, [load(1, "LID", 110)])
    results = r.land(*A, [wire(1, "W3", "awg", 18)])
    assert list(results.values()) == ["applied"]
    assert r.doc["wires"]["W3"]["awg"] == 18 and r.doc["nodes"]["LID"]["power"] == 110
    m = r.report
    assert m["status"] == "clash"
    row = m["rows"][0]
    assert row["key"] == "low_voltage:LID"
    assert row["mine"] >= row["limit"] and row["theirs"] >= row["limit"] > row["merged"]


def test_a_failure_one_side_already_had_is_not_blamed_on_the_merge():
    r = Room("r")
    r.land(*B, [load(1, "LID", 45.5)])
    r.land(*A, [wire(1, "W2", "fuse", 15)])
    assert r.report["status"] == "merged"
    assert [f["key"] for f in r.solved["findings"]] == ["fuse_load:W2"]


def test_same_value_changed_twice_is_held_not_overwritten():
    r = Room("r")
    r.land(*B, [wire(1, "W3", "awg", 12)])
    late = wire(1, "W3", "awg", 18)
    assert r.land(*A, [late])[late["id"]] == "held"
    assert r.doc["wires"]["W3"]["awg"] == 12
    held = r.held[0]
    assert (held["mine"], held["current"]) == (18, 12)
    r.resolve(*A, held["id"], "mine", seen=12)
    assert r.doc["wires"]["W3"]["awg"] == 18 and r.held == []


def test_a_held_edit_cannot_be_settled_against_a_value_nobody_has_seen():
    r = Room("r")
    r.land(*B, [wire(1, "W3", "awg", 12)])
    r.land(*A, [wire(1, "W3", "awg", 18)])
    r.land(*B, [wire(r.rev, "W3", "awg", 10)])
    with pytest.raises(Refused):
        r.resolve(*A, r.held[0]["id"], "mine", seen=12)
    assert r.held[0]["current"] == 10


def test_own_queued_edits_to_one_value_do_not_conflict_with_each_other():
    r = Room("r")
    r.land(*A, [wire(1, "W3", "awg", 16)])
    assert list(r.land(*A, [wire(1, "W3", "awg", 18)]).values()) == ["applied"]


def test_a_resent_batch_is_applied_once():
    r = Room("r")
    batch = [op(1, kind="add", wire={"id": "w-aaaaaa", "a": "PD1", "b": "CPU", "awg": 16, "length": 2.0,
                                     "fuse": 10, "bundle": None})]
    first = r.land(*A, batch)
    rev = r.rev
    assert r.land(*A, batch) == first
    assert r.rev == rev and len(r.doc["wires"]) == 8


def test_editing_a_wire_someone_deleted_is_held_and_can_restore_it():
    r = Room("r")
    r.land(*B, [op(1, kind="remove", key="W5")])
    r.land(*A, [wire(1, "W5", "awg", 16)])
    assert "W5" not in r.doc["wires"]
    r.resolve(*A, r.held[0]["id"], "mine", seen=None)
    assert r.doc["wires"]["W5"]["awg"] == 16


def test_deleting_a_wire_someone_just_changed_is_held():
    r = Room("r")
    r.land(*B, [wire(1, "W5", "length", 3.0)])
    r.land(*A, [op(1, kind="remove", key="W5")])
    assert "W5" in r.doc["wires"] and r.held[0]["kind"] == "delete"


def test_two_wires_drawn_apart_get_different_numbers():
    r = Room("r")
    for who, wid in ((A, "w-aaaaaa"), (B, "w-bbbbbb")):
        r.land(*who, [op(1, kind="add", wire={"id": wid, "a": "PD1", "b": "CPU", "awg": 16, "length": 2.0,
                                              "fuse": 10, "bundle": None})])
    assert [r.doc["wires"][w]["label"] for w in ("w-aaaaaa", "w-bbbbbb")] == ["W8", "W9"]


@pytest.mark.parametrize("bad", [
    {"kind": "set", "target": "wire", "key": "W3", "field": "awg", "value": 17},
    {"kind": "set", "target": "wire", "key": "W3", "field": "length", "value": float("nan")},
    {"kind": "set", "target": "node", "key": "PD1", "field": "power", "value": 50},
    {"kind": "set", "target": "node", "key": "LID", "field": "power", "value": "110"},
    {"kind": "set", "target": "wire", "key": "W3", "field": "label", "value": "x"},
    {"kind": "remove", "key": ["W3"]},
    {"kind": "add", "wire": {"id": "w-aaaaaa", "a": "PD1", "b": "PD1", "awg": 16, "length": 2, "fuse": 10,
                             "bundle": None}},
])
def test_a_bad_edit_is_refused_and_the_good_ones_beside_it_land(bad):
    r = Room("r")
    broken, good = op(1, **bad), wire(1, "W2", "awg", 10)
    results = r.land(*A, [broken, good])
    assert results[broken["id"]].startswith("refused") and results[good["id"]] == "applied"


def test_release_needs_a_clean_drawing_at_the_revision_that_was_read():
    r = Room("r")
    r.land(*B, [load(1, "LID", 110)])
    r.land(*A, [wire(1, "W3", "awg", 18)])
    with pytest.raises(Refused, match="LID"):
        r.release("harness", r.rev)
    r.land(*A, [wire(r.rev, "W3", "awg", 14)])
    with pytest.raises(Refused, match="moved"):
        r.release("harness", r.rev - 1)
    r.release("harness", r.rev)
    assert r.released["rev"] == r.rev


def test_release_waits_for_held_edits():
    r = Room("r")
    r.land(*B, [wire(1, "W2", "awg", 10)])
    r.land(*A, [wire(1, "W2", "awg", 8)])
    with pytest.raises(Refused, match="held"):
        r.release("harness", r.rev)
