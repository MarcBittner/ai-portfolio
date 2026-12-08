from suitresponse import cases, evaluate


def test_committed_set_matches_generator():
    assert cases.labelled() == cases.build_labelled()


def test_eval_is_reproducible_and_passes_its_gate():
    a, b = evaluate.run(), evaluate.run()
    assert a == b
    assert evaluate.gate_failures(a) == []


def test_pinned_numbers():
    r = evaluate.run()
    assert r["cases"] == 48
    assert r["field_accuracy"]["amount"] == 0.8958 and r["field_accuracy"]["deadline"] == 1.0
    assert r["escalation"]["recall"] == 1.0 and r["number_drift"]["caught"] == r["number_drift"]["bad_outputs"] == 172
