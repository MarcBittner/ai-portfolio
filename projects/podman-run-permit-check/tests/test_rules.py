import json
from pathlib import Path

import pytest

from runpermit import form, rules, samples

CASES = json.loads((Path(form.__file__).parent / "cases.json").read_text())


def request(**change):
    return form.read({**CASES["base"], **change})


def broken(req):
    return [r["rule"] for r in rules.check(req)]


def test_there_are_forty_cases():
    assert len(CASES["cases"]) == 40


@pytest.mark.parametrize("case", CASES["cases"], ids=lambda c: c["tries"])
def test_case_gets_the_answer_written_beforehand(case):
    assert broken(request(**case["change"])) == case["broken"]


def test_each_refusal_has_one_sentence_and_a_line_or_a_reason():
    for sample in samples.SAMPLES:
        for refusal in rules.check(form.read(sample["form"])):
            assert refusal["why"].endswith(".")
            assert refusal["lines"] if refusal["mend"] else refusal["no_mend"]


def test_the_easy_way_out_of_the_log_conflict_is_refused():
    reports = form.read(samples.SAMPLES[0]["form"])
    log = next(r for r in rules.check(reports) if r["rule"] == "logfolder")
    assert log["easy"]["folders"] == "/opt/report"
    assert "appfolder" in broken(form.read(log["easy"]))


def test_mending_the_log_moves_it_and_names_the_folder():
    reports = form.read(samples.SAMPLES[0]["form"])
    log = next(r for r in rules.check(reports) if r["rule"] == "logfolder")
    assert log["mend"]["log_file"] == "/var/log/report-builder/report.log"
    assert log["lines"][0] == "Environment=REPORT_LOG=/var/log/report-builder/report.log"
    assert "logfolder" not in broken(form.read(log["mend"]))


def test_mend_after_the_easy_way_takes_the_program_folder_out_again():
    reports = form.read(samples.SAMPLES[0]["form"])
    easy = next(r for r in rules.check(reports) if r["rule"] == "logfolder")["easy"]
    again = next(r for r in rules.check(form.read(easy)) if r["rule"] == "appfolder")
    assert again["mend"]["folders"] == "/var/log/report-builder"
    assert "appfolder" not in broken(form.read(again["mend"]))


def test_without_a_setting_for_the_log_path_there_is_no_line_to_offer():
    log = rules.check(request(log_file="/opt/demo/app.log"))[0]
    assert log["mend"] is None
    assert "makers of the program" in log["no_mend"]


@pytest.mark.parametrize("sample", samples.SAMPLES, ids=lambda s: s["id"])
def test_pressing_mend_until_nothing_is_left_passes(sample):
    current = sample["form"]
    for _ in range(12):
        left = rules.check(form.read(current))
        if not left:
            return
        current = next(r["mend"] for r in left if r["mend"])
    pytest.fail(f"still refused: {left}")
