import json

import pytest

from docreview.candidates import BASELINE, CANDIDATES
from docreview.checks import run_checks, vague_density
from docreview.cli import REPORTS, main
from docreview.data import SLICES, build_cases, load_cases
from docreview.evaluate import cohen_kappa, run_eval, stable
from docreview.gate import check_gate

CASES = load_cases()


def test_corpus_shape_and_frozen_file_matches_generator():
    assert len(CASES) == 60
    assert {c["slice"] for c in CASES} == set(SLICES)
    assert build_cases() == CASES


def test_labels_follow_defects():
    for c in CASES:
        assert c["verdict"] == ("revise" if c["defects"] else "accept")


def test_vagueness_labels_are_separable_from_borderline_clean_docs():
    for c in CASES:
        d = vague_density(c["text"])
        if "vague_language" in c["defects"]:
            assert d > 3.0
        else:
            assert d < 3.0


@pytest.mark.parametrize("name", sorted(CANDIDATES))
def test_run_reproduces_stored_report(name):
    stored = json.loads(REPORTS.read_text())[name]
    assert stable(run_eval(name, CASES)) == stored


def test_run_is_deterministic():
    assert stable(run_eval("rubric-v2", CASES)) == stable(run_eval("rubric-v2", CASES))


def test_each_check_fires_on_its_defect_and_not_on_clean_docs():
    cfg = CANDIDATES["rubric-v2"]
    for c in CASES:
        found = {f.check for f in run_checks(c["text"], c["slice"], cfg)}
        for d in c["defects"]:
            if d != "false_claim":
                assert d in found, (c["id"], d)
        if not c["defects"]:
            assert not found, (c["id"], found)


def test_known_false_claim_flagged_only_when_lexicon_on():
    text = "# Design: x\n## Architecture\nKafka guarantees global ordering across all partitions."
    assert not run_checks(text, "design_doc", CANDIDATES["rubric-v1"]) or all(
        f.check != "false_claim" for f in run_checks(text, "design_doc", CANDIDATES["rubric-v1"]))
    assert any(f.check == "false_claim" for f in run_checks(text, "design_doc", CANDIDATES["rubric-v2"]))


def test_true_statement_near_false_claim_is_not_flagged():
    text = "# Design: x\n## Architecture\nKafka orders events within a partition only, so we key by account."
    assert not any(f.check == "false_claim" for f in run_checks(text, "design_doc", CANDIDATES["rubric-v2"]))


def test_unlisted_false_claim_is_missed_and_reported():
    r = run_eval("rubric-v2", CASES)
    assert any("false_claim" in f["missed"] for f in r["failures"])


def test_kappa():
    assert cohen_kappa([("a", "a"), ("b", "b")]) == 1.0
    assert cohen_kappa([("a", "b"), ("b", "a")]) < 0


def test_gate_passes_improvement_and_names_regressed_slices():
    base = run_eval(BASELINE, CASES)
    assert check_gate(run_eval("rubric-v2", CASES), base)["passed"]
    g = check_gate(run_eval("rubric-v3-fast", CASES), base)
    assert not g["passed"]
    assert {r["slice"] for r in g["reasons"] if r["rule"] == "slice_recall"} == {"migration_plan", "runbook"}


def test_agreement_threshold_is_enforced():
    g = check_gate(run_eval(BASELINE, CASES), run_eval(BASELINE, CASES))
    assert not g["passed"] and g["reasons"][0]["rule"] == "agreement"


def test_cli_exit_codes(capsys):
    assert main(["eval", "--candidate", "rubric-v2"]) == 0
    assert main(["eval", "--candidate", "rubric-v3-fast"]) == 1
    assert "GATE BLOCKED" in capsys.readouterr().out
