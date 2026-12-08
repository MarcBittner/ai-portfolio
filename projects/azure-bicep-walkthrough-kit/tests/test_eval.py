from azure_walkthrough import evaluate


def test_eval_gate_passes_and_covers_every_rule():
    r = evaluate.run(60)
    assert r["pass"], [x for x in r["rules"] if not x["ok"]]
    assert all(x["tp"] > 0 for x in r["rules"])


def test_generator_is_seeded():
    a = [(vars(o), w) for o, w in evaluate.generate(20)]
    assert a == [(vars(o), w) for o, w in evaluate.generate(20)]
