import numpy as np

from ltslice import data, evaluate, model, pipeline


def test_label_rule_is_physical():
    assert data._label("car", 10, 5, 0.0, 1.0, 0.0, 0.0) == 2
    assert data._label("car", 100, 5, 0.0, 1.0, 0.0, 0.0) == 0
    assert data._label("car", 10, 5, 3.0, 1.0, 0.0, 0.0) == 0
    assert data._label("none", 5, 5, 0.0, 1.0, 0.0, 0.0) == 0


def test_train_set_is_skewed_and_test_set_is_stratified():
    tr, te = data.train_set(), data.test_set()
    counts = np.bincount(tr.slice_id)
    assert counts[:2].sum() / counts.sum() > 0.95
    assert set(np.bincount(te.slice_id)) == {200}


def test_balanced_weights_equalise_slices():
    tr = data.train_set()
    w = model.balanced_weights(tr.slice_id, 1.0)
    totals = [w[tr.slice_id == i].sum() for i in range(len(data.SLICES))]
    assert max(totals) - min(totals) < 1e-9


def test_baseline_fails_the_gate_on_tail_slices():
    c = pipeline.compare("baseline")
    assert not c["ship"]
    assert c["metrics"]["car_cut_in"]["brake_recall"] < 0.5


def test_mining_plus_reweight_passes_but_reweight_alone_does_not():
    assert pipeline.compare("mine_and_reweight")["ship"]
    assert not pipeline.compare("reweight")["ship"]


def test_headline_accuracy_hides_the_tail():
    m = pipeline.run("baseline")["metrics"]
    assert m["overall"]["accuracy"] > 0.9
    assert min(m[s]["accuracy"] for s in data.TAIL) < 0.5


def test_gate_flags_a_slice_regression():
    base = pipeline.run("baseline")["metrics"]
    worse = {k: dict(v) for k, v in base.items()}
    worse["highway_follow"]["accuracy"] = base["highway_follow"]["accuracy"] - 0.1
    checks = evaluate.gate(base, worse)
    assert not next(c for c in checks if "single-slice" in c["name"])["pass"]


def test_board_assigns_failures_to_owners():
    b = pipeline.board("baseline")
    assert b["tasks"] and {t["owner"] for t in b["tasks"]} <= {"policy engineer", "world-model engineer", "data engineer"}
    assert pipeline.board("mine_and_reweight")["tasks"] == [] or pipeline.board("mine_and_reweight")["ship"]
