from abl.data import DOMAINS, generate
from abl.evaluate import run
from abl.experiment import run_offline
from abl.variants import NaiveBayes, Rules


def test_generate_is_deterministic_and_balanced():
    a, b = generate("support", 40, 3), generate("support", 40, 3)
    assert a == b
    assert {r["label"] for r in a} == set(DOMAINS["support"]["classes"])
    assert generate("support", 40, 4) != a


def test_variants_predict_known_labels():
    assert Rules("support").predict("please refund again") == "billing"
    nb = NaiveBayes(generate("support", 120, 1))
    assert nb.predict("crash exception today") == "bug"


def test_experiment_reproduces_and_learned_beats_rules():
    r = run_offline("support", 1, 500, 200)
    assert r == run_offline("support", 1, 500, 200)
    assert r["result"]["verdict"] == "B is better"
    assert r["result"]["acc_b"] > r["result"]["acc_a"]


def test_small_sample_is_not_significant():
    assert run_offline("leads", 1, 500, 20)["result"]["verdict"] == "no significant difference"


def test_eval_gate_passes():
    out = run()
    assert out["passed"], out
