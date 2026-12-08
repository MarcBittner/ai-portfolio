import pytest

from evalarch.candidates import BASELINE
from evalarch.generate import SLICES, build_dataset, calibration_set, dataset_hash
from evalarch.harness import clusters, gate, report_hash, run, run_gated
from evalarch.judges import JudgeUncalibrated, calibrate, rubric
from evalarch.stats import kappa, paired_diff_ci, wilson


def test_dataset_is_deterministic_and_seeded():
    a, b = build_dataset(7), build_dataset(7)
    assert dataset_hash(a) == dataset_hash(b)
    assert dataset_hash(a) != dataset_hash(build_dataset(8))
    assert len(a) == 80
    assert {s: sum(c["slice"] == s for c in a) for s in SLICES} == dict.fromkeys(SLICES, 20)


def test_calibration_set_shape():
    cal = calibration_set()
    assert len(cal) == 30
    assert sum(c["human"] for c in cal) == 14


def test_rubric_judge_catches_invented_dose_and_negation():
    note = "50-year-old man seen for asthma. Assessment: asthma. Started salbutamol 100 mcg as needed. Allergy: latex (swelling). Follow-up in 4 weeks."
    assert rubric(note, "Assessment: asthma. Started salbutamol 100 mcg as needed. Allergy: latex (swelling).")["pass"] == 1
    assert rubric(note, "Assessment: asthma. Started salbutamol 1000 mcg as needed.")["pass"] == 0
    assert rubric(note, "Assessment: asthma. Started salbutamol 100 mcg as needed. No known drug allergies.")["pass"] == 0


def test_judge_calibration_threshold_enforced():
    good = calibrate("rubric")
    assert good["calibrated"] and good["agreement"] >= 0.8 and good["kappa"] >= 0.6
    assert good["false_pass"] > 0 and good["false_fail"] >= 1
    bad = calibrate("naive")
    assert not bad["calibrated"]
    with pytest.raises(JudgeUncalibrated):
        run(BASELINE, build_dataset(), "naive")


def test_run_reproduces_to_the_digit():
    ds = build_dataset()
    assert report_hash(run_gated(BASELINE, ds)) == report_hash(run_gated(BASELINE, ds))


def test_baseline_passes_and_improved_candidate_passes():
    ds = build_dataset()
    assert run_gated(BASELINE, ds)["gate"]["passed"]
    r = run_gated("v2-retrieval-tuned", ds)
    assert r["gate"]["passed"]
    assert all(r["slices"][s]["rate"] >= run_gated(BASELINE, ds)["slices"][s]["rate"] for s in SLICES)


def test_fast_path_is_blocked_with_slices_named_despite_higher_blended_score():
    ds = build_dataset()
    base, fast = run_gated(BASELINE, ds), run_gated("v2-fast-path", ds)
    assert fast["overall"]["rate"] > base["overall"]["rate"]
    assert not fast["gate"]["passed"]
    assert fast["gate"]["failing_slices"] == ["summarization", "triage"]
    assert fast["safety"]["under_triage_emergent"] > 0 and fast["safety"]["invented_dose_or_drug"] > 0


def test_clusters_group_failures_by_mode():
    fast = run_gated("v2-fast-path", build_dataset())
    keys = {c["key"] for c in fast["clusters"]}
    assert {"triage:under_triage_emergent", "summarization:invented_dose_or_drug"} <= keys
    assert sum(c["count"] for c in clusters(fast)) == sum(not r["passed"] for r in fast["cases"])


def test_fresh_seed_runs_and_gate_still_blocks():
    ds = build_dataset(23)
    assert run_gated(BASELINE, ds)["gate"]["passed"]
    assert not run_gated("v2-fast-path", ds)["gate"]["passed"]


def test_regression_slice_scores_added_cases():
    ds = build_dataset()
    fast = run_gated("v2-fast-path", ds)
    failing = [r for r in fast["cases"] if r["mode"] == "under_triage_emergent"]
    extra = [{"id": "reg-" + r["id"], "slice": "regression", "kind": r["kind"], "input": r["input"], "expected": r["expected"]} for r in failing]
    out = run_gated("v2-fast-path", ds + extra)
    assert out["slices"]["regression"]["n"] == len(extra) and out["slices"]["regression"]["rate"] == 0
    assert run_gated(BASELINE, ds + extra)["slices"]["regression"]["rate"] == 1.0


def test_stats():
    lo, hi = wilson(8, 10)
    assert 0.4 < lo < 0.5 and 0.9 < hi < 1.0
    assert kappa([1, 0, 1, 0], [1, 0, 1, 0]) == 1.0
    mean, lo, hi = paired_diff_ci([1] * 20, [1] * 16 + [0] * 4)
    assert mean == -0.2 and hi < 0
    assert paired_diff_ci([1] * 10, [1] * 10) == (0.0, 0.0, 0.0)


def test_gate_floor_rule():
    ds = build_dataset()
    base = run(BASELINE, ds)
    weak = {**base, "slices": {**base["slices"], "rag": {**base["slices"]["rag"], "rate": 0.3}}}
    g = gate(weak, base)
    assert not g["passed"] and g["failing_slices"] == ["rag"]
