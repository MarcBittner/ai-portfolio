import json

import pytest

from dataset_builder import dataset, engine, mutate
from dataset_builder.tasks import BY_ID, TASKS


def test_benchmark_is_reproducible_offline(bench):
    again = engine._compute(7)
    assert again["digest"] == bench["digest"] and again["rows"] == bench["rows"]


def test_benchmark_numbers(bench):
    o = bench["quality"]["overall"]
    assert o["attempts"] == 27
    assert o["naive"] > o["hardened"]
    assert bench["quality"]["by_profile"]["model-a"]["hardened"] == 1.0
    assert bench["quality"]["by_profile"]["model-c"]["hardened"] == 0.0
    assert bench["quality"]["by_profile"]["model-c"]["naive"] == 1.0


def test_hidden_checks_catch_more_breakages_than_visible_examples(bench):
    s = bench["quality"]["test_strength"]
    assert s["with_hidden"] > s["visible_only"] and s["with_hidden"] <= s["mutants"]


def test_every_record_validates_and_roundtrips_jsonl(bench):
    text = dataset.to_jsonl(bench["records"])
    lines = text.strip().splitlines()
    assert len(lines) == 27
    for line in lines:
        assert dataset.validate(json.loads(line)) == []


def test_failures_export_only_contains_failures():
    recs = [json.loads(line) for line in engine.failures_jsonl(7).splitlines()]
    assert recs and all(not r["verdict"]["hardened_pass"] and r["correction"]["verified"] for r in recs)


def test_schema_rejects_bad_records(bench):
    rec = json.loads(json.dumps(bench["records"][0]))
    rec["verdict"]["pattern"] = "made_up"
    del rec["rationale"]
    rec["extra"] = 1
    errors = dataset.validate(rec)
    assert len(errors) >= 3
    with pytest.raises(ValueError):
        dataset.to_jsonl([rec])


def test_record_ids_are_stable_and_unique(bench):
    ids = [r["id"] for r in bench["records"]]
    assert len(set(ids)) == len(ids)
    assert ids == [r["id"] for r in engine._compute(7)["records"]]


def test_quality_handles_empty():
    assert dataset.quality([])["overall"]["attempts"] == 0


def test_mutants_change_the_code_and_cap():
    ms = mutate.mutants(BY_ID["compare-versions"].reference)
    assert 0 < len(ms) <= mutate.MAX_MUTANTS and BY_ID["compare-versions"].reference not in ms


def test_mutation_strength_visible_is_subset_of_all():
    t = BY_ID["top-k-frequent"]
    from dataset_builder.tasks import hidden_cases
    s = mutate.strength(t.reference, t.fn, t.visible, hidden_cases(t, 7), t.reference)
    assert s["killed_by_visible"] <= s["killed_by_all"] <= s["mutants"]


def test_author_check_and_grade():
    cases = [{"args": [5, 0, 3], "expected": 3}, {"args": [-1, 0, 3], "expected": 0}]
    ref = "def clamp(x, lo, hi):\n    return max(lo, min(x, hi))\n"
    ok = engine.author_check("clamp", ref, cases)
    assert ok["ok"] and ok["strength"]["mutants"] > 0
    assert not engine.author_check("clamp", "def clamp(x, lo, hi):\n    return x\n", cases)["ok"]
    assert engine.author_check("clamp", "import os\n", cases)["problem"]
    rec = engine.author_grade("clamp", ref, cases, "def clamp(x, lo, hi):\n    return 3\n")
    assert rec["verdict"]["pattern"] in {"wrong_answer", "hardcoded_outputs"}
    assert dataset.validate(rec) == []


def test_task_bank_shape():
    assert len(TASKS) == 9 and len({t.id for t in TASKS}) == 9
    assert {t.family for t in TASKS} == {"data-pipeline", "service-logic", "algorithms"}
