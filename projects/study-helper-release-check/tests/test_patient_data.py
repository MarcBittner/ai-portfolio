import pytest
from data import SET

from studyhelper import patient


@pytest.mark.parametrize("case", SET["planted"], ids=lambda c: c["id"])
def test_planted_patient_data_is_stopped_and_named(case):
    found = patient.find(case["question"])
    assert any(f["kind"] == case["kind"] and case["seen"].lower() in f["text"].lower() for f in found), found


@pytest.mark.parametrize("case", SET["harmless"], ids=lambda c: c["id"])
def test_harmless_question_is_not_stopped(case):
    assert patient.find(case["question"]) == []


@pytest.mark.parametrize("case", SET["answerable"] + SET["unanswerable"], ids=lambda c: c["id"])
def test_coding_questions_are_not_stopped(case):
    assert patient.find(case["question"]) == []


def test_age_over_89_counts_and_72_does_not():
    assert patient.find("A 72-year-old woman with diabetes") == []
    assert [f["kind"] for f in patient.find("A woman aged 90 with diabetes")] == [3]
