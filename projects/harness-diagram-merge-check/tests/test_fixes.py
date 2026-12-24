import json

import pytest

from harnessmerge import ai, fixes
from harnessmerge.drawing import apply, sample
from harnessmerge.physics import solve


@pytest.fixture
def broken():
    doc = apply(sample(), {"kind": "set", "target": "wire", "key": "W3", "field": "awg", "value": 18})
    return apply(doc, {"kind": "set", "target": "node", "key": "LID", "field": "power", "value": 110})


def after(doc, option):
    for o in option["ops"]:
        doc = apply(doc, o)
    return doc


def test_every_offered_fix_clears_the_drawing_when_solved_again(broken):
    found = fixes.search(broken, set())
    assert found["options"] and found["tested"] > len(found["options"])
    for option in found["options"]:
        assert solve(after(broken, option))["findings"] == []
    grams = [o["grams"] for o in found["options"]]
    assert grams == sorted(grams)


def test_a_wire_marked_leave_alone_is_not_touched(broken):
    found = fixes.search(broken, {"W3"})
    assert found["options"]
    for option in found["options"]:
        assert after(broken, option)["wires"]["W3"] == broken["wires"]["W3"]


def test_nothing_is_offered_when_every_wire_is_locked(broken):
    assert fixes.search(broken, set(broken["wires"]))["options"] == []


def says(changes):
    return lambda *_: (json.dumps({"changes": changes}), "test model")


def test_a_model_fix_that_passes_is_offered_first(broken):
    r = ai.propose(broken, set(), "v", chat=says([{"wire": "W3", "awg": 12}]))
    assert r["source"] == "test model" and r["options"][0]["by"] == "model"
    assert solve(after(broken, r["options"][0]))["findings"] == []


@pytest.mark.parametrize("changes, why", [
    ([{"wire": "W4", "awg": 16}], "still fails"),
    ([{"load": "LIDAR", "power": 45}], "only wires"),
    ([{"wire": "W3", "length": 1}], "length"),
    ([{"wire": "W99", "awg": 12}], "W99"),
    ([{"add": {"from": "PD1", "to": "LIDAR", "awg": 16, "length": 0.5, "fuse": 7.5}}], "shorter"),
    ([], "no change"),
    ("nonsense", "read"),
])
def test_a_model_fix_that_does_not_hold_is_replaced_by_the_rules(broken, changes, why):
    r = ai.propose(broken, set(), "v", chat=says(changes))
    assert why in r["note"]
    assert r["source"] == "rules" and all(o["by"] == "rules" for o in r["options"]) and r["options"]


def test_the_model_cannot_touch_a_locked_wire(broken):
    r = ai.propose(broken, {"W3"}, "v", chat=says([{"wire": "W3", "awg": 12}]))
    assert "leave" in r["note"] and r["source"] == "rules"


def test_a_dead_gateway_falls_back_to_the_rules(broken, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = ai.propose(broken, set(), "v")
    assert r["source"] == "rules" and "did not answer" in r["note"] and r["options"]
