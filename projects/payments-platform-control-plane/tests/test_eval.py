from payments_platform.evaluate import generate, run


def test_eval_gate_passes():
    r = run()
    assert r["passed"], r["misses"]
    assert r["cases"] == 61


def test_generator_is_deterministic():
    assert generate(7)[1] == generate(7)[1]


def test_generated_labels_cover_every_class():
    kinds = {k for i in range(60) for k, _ in generate(i)[1]}
    assert len(kinds) == 9


def test_diagnosis_gate_and_near_misses():
    r = run()["diagnosis"]
    assert r["accuracy"] >= 0.95 and r["cases"] == 100
