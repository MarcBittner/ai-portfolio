import json

import pytest

from structft import evalharness as E


def test_field_score_counts_leaves():
    gold = {"a": 1, "b": {"c": "x"}, "d": [1, 2], "e": True}
    assert E.field_score(gold, gold) == (5, 5)
    assert E.field_score(gold, {"a": 1, "b": {"c": "y"}, "d": [1, 3], "e": 1}) == (2, 5)
    assert E.field_score(gold, None) == (0, 5)


def test_numeric_tolerance_but_no_bool_int_confusion():
    assert E.field_score({"a": 1.0}, {"a": 1}) == (1, 1)
    assert E.field_score({"a": True}, {"a": 1}) == (0, 1)


def test_repair_beats_no_repair(eval_docs):
    rep = E.offline_report(eval_docs)
    base, fixed = rep["rows"]
    assert fixed["schema_valid_final"] == 1.0
    assert base["schema_valid_final"] == base["schema_valid_first_try"] < 1.0
    assert fixed["field_exact_match"] > base["field_exact_match"]
    assert fixed["mean_repair_rounds"] > 0 == base["mean_repair_rounds"]
    assert fixed["doc_exact_match"] < 1.0  # repair capacity leaves two documents wrong


def test_recorded_results_reproduce(eval_docs):
    assert E.offline_report(eval_docs) == json.loads(E.RESULTS.read_text())


def test_lora_row_is_never_a_number():
    lora = json.loads(E.RESULTS.read_text())["lora"]
    assert lora["measured"] is False and "not measured" in lora["status"]


def test_compare_without_tuned_model_reports_not_measured(eval_docs):
    out = E.compare(eval_docs[:5], base_provider="offline")
    assert out["before"]["measured"] and out["after"]["measured"] is False


def test_compare_with_tuned_model_runs_second_arm(eval_docs, monkeypatch):
    monkeypatch.setenv("STRUCTFT_TUNED_MODEL", "tuned:test")
    out = E.compare(eval_docs[:5], base_provider="offline")
    assert out["after"]["measured"] and "tuned:test" in out["after"]["label"]


@pytest.mark.parametrize("field", ["cost_usd"])
def test_offline_cost_is_zero(eval_docs, field):
    assert all(r[field] == 0 for r in E.offline_report(eval_docs)["rows"])
