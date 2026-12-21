from valpipe import data, gate, model, pipeline
from valpipe import scenarios as sc


def verdict(name):
    return pipeline.run(sc.FEEDS[name])["verdict"]


def test_normal_and_duplicate_days_publish():
    assert verdict("clean") == "PUBLISH"
    r = pipeline.run(sc.FEEDS["duplicates"])
    assert r["verdict"] == "PUBLISH" and r["dropped"] == 90


def test_unit_change_and_null_surge_are_held():
    u = pipeline.run(sc.FEEDS["units"])
    assert u["verdict"] == "HOLD" and "unit change" in u["reasons"][0] and u["metrics"]["ppe10"] < 5
    n = pipeline.run(sc.FEEDS["nulls"])
    assert n["verdict"] == "HOLD" and "bedrooms" in n["reasons"][0]


def test_mix_shift_warns_but_market_move_holds():
    assert verdict("mix") == "PUBLISH_WITH_WARNING"
    assert verdict("market") == "HOLD"


def test_psi_zero_for_identical_distributions():
    d = {"a": 0.5, "b": 0.5}
    assert pipeline.psi(d, d) == 0


def test_model_fit_recovers_signal():
    m = model.fit(data.make(800, 1), model.BASE)
    assert model.metrics(m, data.make(500, 2))["ppe10"] > 65


def run_gate(name):
    c = sc.CANDIDATES[name]
    return gate.compare(c["feats"], gate.evaluate(c["feats"], c["hoods"]))


def test_gate_promotes_honest_improvement():
    assert run_gate("condition")["verdict"] == "PROMOTE"


def test_gate_blocks_leakage_even_though_accuracy_is_perfect():
    g = run_gate("leaky")
    assert g["verdict"] == "BLOCK" and "leakage" in g["reasons"][0]


def test_gate_blocks_segment_collapse_hidden_in_overall():
    g = run_gate("three_areas")
    assert g["verdict"] == "BLOCK" and any("N4" in r for r in g["reasons"])
