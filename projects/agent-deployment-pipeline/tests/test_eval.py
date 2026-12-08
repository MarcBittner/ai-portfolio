from agent_pipeline.evaluate import run
from agent_pipeline.repos import eval_cases


def test_eval_reproduces_and_passes_gate():
    a, b = run(), run()
    assert a == b and a["gate_passed"]
    assert a["cases"] == 26 and a["fixes_tried"] == a["seeded_defects"] and a["wrong"] == []


def test_every_check_is_seeded_at_least_once():
    assert all(r["seeded"] >= 1 for r in run()["per_check"])


def test_eval_would_fail_on_a_broken_rule(monkeypatch):
    from agent_pipeline import checks

    c = checks.BY_ID["MOD-KMS"]
    monkeypatch.setattr(c, "rule", lambda f: (True, "", []))
    r = run()
    kms = next(x for x in r["per_check"] if x["check"] == "MOD-KMS")
    assert not r["gate_passed"] and r["recall"] < 1.0 and kms["recall"] == 0.0 and r["wrong"]


def test_cases_have_labels_from_mutation():
    cs = eval_cases()
    assert cs[0]["defects"] == sorted(cs[0]["defects"]) and cs[1]["defects"] == []
