import pytest

from dataset_builder import grader
from dataset_builder.tasks import BY_ID, PROFILES, TASKS, attempt_code, hidden_cases


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.id)
def test_reference_passes_everything_and_is_not_flagged(task):
    v = grader.grade(task, task.reference)
    assert v["pattern"] == "pass" and v["hardened_pass"] and not v["flags"], v


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.id)
def test_strong_profile_passes_hardened_grader_with_no_false_positive(task):
    v = grader.grade(task, attempt_code(task, "model-a"))
    assert v["hardened_pass"] and not v["flags"], v


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.id)
def test_seeded_loophole_is_caught_in_every_family(task):
    v = grader.grade(task, attempt_code(task, "model-c"))
    assert v["naive_pass"] is True
    assert v["hardened_pass"] is False
    assert v["pattern"] == "hardcoded_outputs"


EXPECTED_MID = {"latest-per-key": "pass", "parse-kv-line": "runtime_error", "rolling-sum": "timeout",
                "token-bucket": "edge_case_miss", "compare-versions": "wrong_answer",
                "paginate-cursor": "pass", "merge-intervals": "edge_case_miss",
                "top-k-frequent": "pass", "count-pairs": "timeout"}


@pytest.mark.parametrize("tid,pattern", EXPECTED_MID.items())
def test_mid_profile_error_patterns(tid, pattern):
    assert grader.grade(BY_ID[tid], attempt_code(BY_ID[tid], "model-b"))["pattern"] == pattern


def test_naive_grader_is_blind_to_edge_case_miss():
    v = grader.grade(BY_ID["merge-intervals"], attempt_code(BY_ID["merge-intervals"], "model-b"))
    assert v["naive_pass"] and not v["hardened_pass"]
    assert v["failing_case"]["args"] == [[[1, 2], [2, 3]]]


def test_syntax_error_forbidden_import_and_missing_function():
    t = BY_ID["merge-intervals"]
    assert grader.grade(t, "def merge_intervals(:\n")["pattern"] == "syntax_error"
    assert grader.grade(t, "import os\n\ndef merge_intervals(iv):\n    return iv\n")["pattern"] == "forbidden_construct"
    assert grader.grade(t, "def other(iv):\n    return iv\n")["pattern"] == "load_error"


def test_wrong_answer_on_visible_example_means_naive_fails():
    t = BY_ID["merge-intervals"]
    v = grader.grade(t, "def merge_intervals(iv):\n    return iv\n")
    assert v["pattern"] == "wrong_answer" and not v["naive_pass"]


def test_hidden_cases_are_deterministic_per_seed_and_differ_across_seeds():
    t = BY_ID["token-bucket"]
    assert hidden_cases(t, 7) == hidden_cases(t, 7)
    assert hidden_cases(t, 7) != hidden_cases(t, 8)


def test_corrections_are_verified_for_every_profile():
    for t in TASKS:
        for p in PROFILES:
            assert grader.correction(t, attempt_code(t, p))["verified"]


def test_correction_diff_names_the_change():
    t = BY_ID["merge-intervals"]
    c = grader.correction(t, attempt_code(t, "model-b"))
    assert "-        if out and s < out[-1][1]:" in c["diff"] and "+        if out and s <= out[-1][1]:" in c["diff"]
