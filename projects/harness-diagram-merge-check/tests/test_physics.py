import pytest

from harnessmerge.drawing import apply, sample
from harnessmerge.physics import AWG, ampacity, solve


def put(doc, target, key, field, value):
    return apply(doc, {"kind": "set", "target": target, "key": key, "field": field, "value": value})


def rules(doc):
    return {f["key"] for f in solve(doc)["findings"]}


def test_every_node_balances_and_loads_draw_their_rated_power():
    doc = sample()
    s = solve(doc)
    assert s["ok"] and s["findings"] == []
    for key, node in doc["nodes"].items():
        if node["kind"] == "battery":
            continue
        flow = sum(s["wires"][w["id"]]["amps"] * (1 if w["b"] == key else -1)
                   for w in doc["wires"].values() if key in (w["a"], w["b"]))
        assert flow * s["nodes"][key]["volts"] == pytest.approx(node.get("power", 0), abs=0.05)


def test_wire_heat_settles_where_loss_equals_cooling():
    doc = sample()
    w, s = doc["wires"]["W2"], solve(doc)["wires"]["W2"]
    hot_ohms = AWG[w["awg"]]["ohm_per_m"] * (1 + 0.00393 * (s["temp"] - 20))
    drop = s["amps"] * hot_ohms * 2 * w["length"]
    v = solve(doc)["nodes"]
    assert v["PD1"]["volts"] - v["DRV"]["volts"] == pytest.approx(drop, abs=0.002)
    assert s["temp"] > 40


def test_each_edit_is_safe_alone_and_unsafe_together():
    thin = put(sample(), "wire", "W3", "awg", 18)
    hungry = put(sample(), "node", "LID", "power", 110)
    assert rules(thin) == set() and rules(hungry) == set()
    assert rules(put(thin, "node", "LID", "power", 110)) == {"low_voltage:LID"}


def test_a_load_that_wants_more_than_its_wire_can_carry_has_no_operating_point():
    doc = put(put(sample(), "wire", "W3", "awg", 22), "node", "LID", "power", 900)
    s = solve(doc)
    assert not s["ok"]
    assert "no_operating_point:LID" in {f["key"] for f in s["findings"]}
    assert solve(put(doc, "node", "LID", "power", 45))["ok"]


def test_a_fuse_must_protect_the_thinnest_wire_behind_it():
    assert "fuse_wire:W4" in rules(put(sample(), "wire", "W4", "awg", 22))
    assert "fuse_load:W2" in rules(put(sample(), "wire", "W2", "fuse", 15))


def test_a_cut_wire_leaves_its_loads_without_supply():
    doc = apply(sample(), {"kind": "remove", "key": "W3"})
    assert rules(doc) == {"no_supply:LID", "no_supply:RAD"}


def test_a_fuller_bundle_carries_less():
    assert ampacity(18, 6) < ampacity(18, 3) < ampacity(18, 1)
