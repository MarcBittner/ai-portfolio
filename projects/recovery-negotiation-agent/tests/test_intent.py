from recoveryagent import intent
from recoveryagent.evaluate import INTENT_SET, intent_eval


def test_rule_order_cease_beats_threat():
    assert intent.by_rules("stop calling me or I'll sue") == "cease"


def test_labelled_set_accuracy_floor_and_honest_misses():
    r = intent_eval()
    assert r["accuracy"] >= 0.9 and r["n"] == len(INTENT_SET)
    assert {m["expected"] for m in r["misses"]} <= {"too_high", "other"}


def test_model_only_for_other_and_label_must_be_allowed(fake_model):
    fake_model["reply"] = "Dispute."
    assert intent.classify("hmm", "v")[0] == "dispute"
    fake_model["reply"] = "wire me money"
    label, meta = intent.classify("hmm", "v")
    assert label == "other" and "not an allowed" in meta["model_note"]
    fake_model["reply"] = "cease"
    assert intent.classify("what can I do", "v")[1]["source"] == "rules"


def test_no_gateway_is_other():
    assert intent.classify("hmm", "v")[0] == "other"
