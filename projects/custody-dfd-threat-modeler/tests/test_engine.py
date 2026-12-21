import pytest

from cdtm import engine, model


def test_v1_is_held_with_critical_signer_threats():
    r = engine.analyze(model.sample("withdrawal-v1"))
    assert r["verdict"]["call"] == "HOLD"
    open_ids = {f["id"] for f in r["findings"] if f["status"] == "open"}
    assert {"K1:signer", "K2:signer", "K3:signer", "F3:f3"} <= open_ids
    assert r["by_rating"]["Critical"] >= 3


def test_v2_only_ledger_restore_gap_open():
    r = engine.analyze(model.sample("withdrawal-v2"))
    open_ids = [f["id"] for f in r["findings"] if f["status"] == "open"]
    assert open_ids == ["S3:ledger"]
    assert r["verdict"]["call"] == "SHIP WITH CONDITIONS"


def test_fixing_the_gap_ships():
    d = model.sample("withdrawal-v2")
    d["components"][4]["restore_tested"] = True
    assert engine.analyze(d)["verdict"]["call"] == "SHIP"


@pytest.mark.parametrize("field,value,rule", [
    ("keys_in_hsm", False, "K1"), ("policy_checks", False, "K2"), ("quorum", 1, "K3"),
])
def test_each_signer_control_on_its_own(field, value, rule):
    d = model.sample("withdrawal-v2")
    next(c for c in d["components"] if c["id"] == "signer")[field] = value
    open_rules = {f["rule"] for f in engine.analyze(d)["findings"] if f["status"] == "open"}
    assert rule in open_rules


def test_internet_exposure_raises_likelihood():
    r = engine.analyze(model.sample("withdrawal-v1"))
    f1 = next(f for f in r["findings"] if f["id"] == "F4:f1")
    f4 = next(f for f in r["findings"] if f["id"] == "F4:f4")
    assert f1["likelihood"] == f4["likelihood"] + 1


def test_next_change_removes_exactly_the_computed_exposure():
    d = model.sample("withdrawal-v1")
    r = engine.analyze(d)
    top = r["next_changes"][0]
    after = engine.analyze(engine.apply_change(d, top["change"]))
    assert r["exposure"] - after["exposure"] == top["removes"] > 0
    assert top["removes"] == max(c["removes"] for c in r["next_changes"])


def test_compare_lists_closed_and_introduced():
    a, b = model.sample("withdrawal-v1"), model.sample("withdrawal-v2")
    c = engine.compare(a, b)
    assert "K1:signer" in c["closed"] and "S3:ledger" not in c["closed"]
    assert c["after"]["exposure"] < c["before"]["exposure"]
    assert c["introduced"] == []


def test_invalid_designs_rejected():
    d = model.sample("withdrawal-v1")
    d["flows"][0]["dst"] = "ghost"
    with pytest.raises(ValueError, match="ghost"):
        engine.analyze(d)
    d = model.sample("withdrawal-v1")
    d["components"][0]["zone"] = "moon"
    with pytest.raises(ValueError, match="zone"):
        engine.analyze(d)


def test_register_csv_and_doc():
    d = model.sample("withdrawal-v1")
    r = engine.analyze(d)
    rows = engine.register_csv(r).splitlines()
    assert rows[0].startswith("id,element") and len(rows) == len(r["findings"]) + 1
    doc = engine.design_doc(d, r)
    assert "HOLD" in doc and "Required before build" in doc


def test_lightning_sample_flags_hot_key():
    r = engine.analyze(model.sample("lightning"))
    open_ids = {f["id"] for f in r["findings"] if f["status"] == "open"}
    assert {"K1:ln", "K3:ln", "F3:l3", "S1:chan"} <= open_ids
