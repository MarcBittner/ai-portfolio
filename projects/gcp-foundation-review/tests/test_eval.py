from gcp_foundation import evaluate


def test_eval_gate_passes_and_seed_matches_key():
    r = evaluate.run()
    assert r["passed"], r["misses"]
    assert r["cases"] == 61 and r["plans"]["cases"] == 100
    assert not [m for m in r["misses"] if m["case"] == "seeded"]


def test_eval_is_reproducible():
    assert evaluate.run(10) == evaluate.run(10)
