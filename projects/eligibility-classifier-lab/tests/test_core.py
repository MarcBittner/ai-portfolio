import json
from pathlib import Path

import pytest

from eligibility_lab import cli
from eligibility_lab import evaluate as ev
from eligibility_lab.classifiers import PRESETS, classify, retrieve
from eligibility_lab.data import BASE_CASES, SLICES
from eligibility_lab.metrics import cohen_kappa, confusion, per_class
from eligibility_lab.rulebook import ELIGIBLE, INELIGIBLE, LABELS, LMN

STORED = Path(__file__).resolve().parents[1] / "reports" / "baseline-retrieval-v2.json"


def test_dataset_shape():
    assert len(BASE_CASES) == 80
    assert {c.slice for c in BASE_CASES} == set(SLICES)
    assert all(sum(c.slice == s for c in BASE_CASES) == 20 for s in SLICES)
    assert {c.gold for c in BASE_CASES} == set(LABELS)
    assert len({c.id for c in BASE_CASES}) == 80


def test_kappa_known_values():
    assert cohen_kappa(["a", "b"], ["a", "b"]) == 1.0
    assert cohen_kappa(["a", "a", "b", "b"], ["a", "b", "a", "b"]) == 0.0
    assert ev.label_quality(list(BASE_CASES))["kappa"] >= ev.POLICY["min_kappa"]


def test_confusion_and_per_class():
    conf = confusion([ELIGIBLE, LMN, LMN, INELIGIBLE], [ELIGIBLE, LMN, INELIGIBLE, INELIGIBLE])
    assert conf[LMN][INELIGIBLE] == 1
    pc = per_class(conf)
    assert pc[LMN]["recall"] == 0.5 and pc[INELIGIBLE]["precision"] == 0.5


def test_retrieval_is_deterministic_and_relevant():
    a = retrieve("Digital blood pressure monitor", "Upper arm cuff", 3)
    assert a == retrieve("Digital blood pressure monitor", "Upper arm cuff", 3)
    assert a[0][0] == "R1"


@pytest.mark.parametrize(("title", "desc", "label", "rule"), [
    ("Three year protection plan", "Covers parts", INELIGIBLE, "R9"),
    ("Wellness gift box", "Protein bars and chocolate truffles", INELIGIBLE, "R11"),
    ("Compression socks 20-30 mmHg", "medical-grade", ELIGIBLE, "R12"),
    ("Detox cleanse tea", "flushes toxins", INELIGIBLE, "R10"),
    ("Protein powder", "sugar-free whey", LMN, "R3"),
])
def test_v2_exclusion_and_cues(title, desc, label, rule):
    p = classify(title, desc, PRESETS["retrieval-v2"])
    assert (p.label, p.rule) == (label, rule)


def test_wide_lets_a_bundle_through():
    p = classify("Sleep wellness bundle", "Weighted blanket and chocolate truffles", PRESETS["retrieval-v2-wide"])
    assert p.label == LMN


def test_run_reproduces_stored_report():
    rep = ev.run(list(BASE_CASES), PRESETS["retrieval-v2"])
    assert json.loads(json.dumps(ev.stable(rep))) == json.loads(STORED.read_text())


def _gate(name):
    cases = list(BASE_CASES)
    rep = ev.run(cases, PRESETS[name])
    return ev.gate(rep, ev.run(cases, PRESETS[ev.PRODUCTION]), ev.label_quality(cases)), rep


def test_winner_passes_gate():
    g, rep = _gate("retrieval-v2")
    assert g["passed"] and rep["accuracy"] > _gate("retrieval-v1")[1]["accuracy"]


def test_regressed_candidate_blocked_with_slices_named():
    g, rep = _gate("retrieval-v2-wide")
    assert not g["passed"]
    assert {"sleep", "environment"} <= set(g["failing_slices"])
    assert rep["accuracy"] > _gate("retrieval-v1")[1]["accuracy"], "blocked despite higher accuracy"


def test_gate_blocks_on_poor_labels():
    cases = list(BASE_CASES)
    rep = ev.run(cases, PRESETS["retrieval-v2"])
    g = ev.gate(rep, ev.run(cases, PRESETS[ev.PRODUCTION]), {"kappa": 0.5})
    assert not g["passed"] and g["checks"][0]["name"] == "label quality"


def test_judge_severity():
    cases = {c.id: c for c in BASE_CASES}
    rep = ev.run(list(BASE_CASES), PRESETS["retrieval-v2-wide"])
    row = next(r for r in rep["cases"] if r["id"] == "C056")
    j = ev.judge(cases["C056"], row)
    assert j["verdict"] == "wrong" and j["severity"] == "compliance risk" and "R8" in j["rationale"]
    ok = next(r for r in rep["cases"] if r["ok"])
    assert ev.judge(cases[ok["id"]], ok)["verdict"] == "correct"


def test_clusters_group_failures():
    rep = ev.run(list(BASE_CASES), PRESETS["retrieval-v2"])
    cl = ev.clusters(list(BASE_CASES), rep)
    assert sum(len(c["case_ids"]) for c in cl) == sum(not r["ok"] for r in rep["cases"])
    neg = next(c for c in cl if c["trait"] == "negated modifier")
    assert set(neg["case_ids"]) == {"C014", "C051"}


def test_cli_exit_codes(capsys):
    assert cli.main(["eval", "--candidate", "retrieval-v2"]) == 0
    assert cli.main(["eval", "--candidate", "retrieval-v2-wide"]) == 1
    assert "BLOCKED" in capsys.readouterr().out
