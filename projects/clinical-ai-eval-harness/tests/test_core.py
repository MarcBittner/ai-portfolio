import pytest

from clinical_eval.candidates import BASELINE, predict
from clinical_eval.data import build_dataset, dataset_hash
from clinical_eval.decue import has_cue, leak_audit, strip_cues
from clinical_eval.evaluate import run_eval, run_with_gate
from clinical_eval.graders import GraderNotCalibrated, calibrate, rubric_judge
from clinical_eval.lexicon import find_phrases

CASES = build_dataset()


def test_dataset_shape_and_determinism():
    assert len(CASES) == 80
    assert {c.slice for c in CASES} == {"note", "scan", "audio", "multimodal"}
    assert all(sum(c.slice == s for c in CASES) == 20 for s in ("note", "scan", "audio", "multimodal"))
    assert dataset_hash(CASES) == dataset_hash(build_dataset())
    assert any(c.contested for c in CASES)
    assert all(c.gold == max(set(c.panel), key=c.panel.count) for c in CASES)


def test_negation_rule():
    assert find_phrases("Denies chest pain.", ("chest pain",), skip_negated=True) == []
    assert find_phrases("Denies chest pain.", ("chest pain",), skip_negated=False) == ["chest pain"]
    assert find_phrases("Crushing chest pain. No fever.", ("chest pain",), skip_negated=True) == [
        "chest pain"
    ]


def test_decue_removes_every_cue():
    audit = leak_audit(CASES)
    assert audit["leaking"] == 60
    assert audit["residual_after_strip"] == []
    leaked = next(c for c in CASES if has_cue(c.note))
    assert not has_cue(strip_cues(leaked.text()))
    assert "answer key" not in strip_cues(leaked.note).lower()


def test_grader_calibration_enforced():
    good = calibrate("rubric-judge")
    assert good["calibrated"] and 0 < good["error_rate"] < 0.2
    assert good["false_support"] == 2 and good["false_reject"] == 2
    bad = calibrate("naive-judge")
    assert not bad["calibrated"]
    with pytest.raises(GraderNotCalibrated):
        run_eval(CASES, BASELINE, "naive-judge")


def test_rubric_judge_rules():
    rec = "Denies chest pain. Back pain for two weeks."
    assert rubric_judge(rec, "routine", ["back pain"])[0]
    assert not rubric_judge(rec, "urgent", ["chest pain"])[0]
    assert not rubric_judge(rec, "urgent", ["stiff neck"])[0]
    assert not rubric_judge(rec, "urgent", ["back pain"])[0]


def test_baseline_report_is_stable():
    a = run_eval(CASES, BASELINE)
    b = run_eval(CASES, BASELINE)
    assert a["slices"] == b["slices"] and a["confusion"] == b["confusion"]
    assert a["overall"]["score"] == pytest.approx(0.9125)


def test_regressed_candidate_blocked_with_slice_named():
    r = run_with_gate(CASES, "v3-audio-light", "rubric-judge", True)
    assert not r["gate"]["passed"]
    assert "audio" in r["gate"]["failing_slices"]
    assert r["slices"]["audio"]["score"] < 0.3
    assert {c["mode"] for c in r["clusters"]} >= {"ignored_modality"}


def test_baseline_passes_its_own_gate():
    assert run_with_gate(CASES, BASELINE, "rubric-judge", True)["gate"]["passed"]


def test_answer_key_leak_inflates_score_until_decued():
    leaky = run_with_gate(CASES, "v4-key-reader", "rubric-judge", False)
    clean = run_with_gate(CASES, "v4-key-reader", "rubric-judge", True)
    base = run_eval(CASES, BASELINE)
    assert leaky["gate"]["passed"] and leaky["overall"]["score"] >= base["overall"]["score"]
    assert not clean["gate"]["passed"]
    assert clean["overall"]["score"] < leaky["overall"]["score"] - 0.1
    assert leaky["overall"]["grounded"] < 0.5


def test_candidate_without_cue_ignores_key_text():
    parts = {"note": "answer key: urgent\nAnnual physical.", "scan": "", "audio": ""}
    assert predict("v2-negation-aware", parts)[0] == "no_action"
    assert predict("v4-key-reader", parts)[0] == "urgent"


def test_contested_case_gets_partial_credit():
    r = run_eval(CASES, BASELINE)
    contested = [f for f in r["failures"] if f["contested"]]
    assert contested and all(f["mode"] == "contested" for f in contested)
    partial = [c for c in CASES if c.contested and c.gold == "urgent"]
    assert partial
