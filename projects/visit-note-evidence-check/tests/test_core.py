import pytest

from notecheck.check import quantities, review
from notecheck.data import VISITS


def kinds(visit):
    v = VISITS[visit]
    r = review(v["turns"], v["note"], [])
    flags = {(i, p["kind"]) for i, ln in enumerate(r["lines"]) for p in ln["problems"]}
    return flags, [m["term"] for m in r["left_out"]], r


@pytest.mark.parametrize("visit,flags,missing", [
    ("pressure", {(0, "number"), (2, "opposite"), (4, "not said")}, ["ibuprofen"]),
    ("cough", {(0, "number"), (1, "opposite")}, ["penicillin allergy"]),
    ("sugar", {(4, "number")}, ["numbness in the feet"]),
])
def test_each_planted_fault_is_found_and_nothing_else(visit, flags, missing):
    got, left, r = kinds(visit)
    assert got == flags
    assert left == missing
    assert not r["can_sign"]


def test_fixed_note_can_be_signed_and_code_is_released():
    v = VISITS["pressure"]
    lines = [dict(x) for x in v["note"]]
    lines[0]["text"] = "Taking lisinopril 10 mg once a day; ibuprofen most days."
    lines[2]["text"] = "Dizziness when standing."
    del lines[4]
    r = review(v["turns"], lines, [])
    assert r["can_sign"], r
    assert r["codes"] == [{"code": "I10", "term": "high blood pressure", "ready": True}]


def test_code_held_until_its_line_passes():
    turns = [{"who": "Patient", "text": "I have a cough."}]
    r = review(turns, [{"section": "A", "text": "Pneumonia."}], [])
    assert r["codes"] == [{"code": "J18.9", "term": "pneumonia", "ready": False}]


def test_a_question_alone_is_not_evidence():
    turns = [{"who": "Clinician", "text": "Any chest pain?"}, {"who": "Patient", "text": "My knee hurts."}]
    r = review(turns, [{"section": "S", "text": "Reports chest pain."}], [])
    assert r["lines"][0]["problems"][0]["kind"] == "not said"


def test_spoken_numbers():
    assert quantities("ten milligrams once a day, 142 over 90") == [("10", "mg"), ("1", "per-day"), ("142/90", "blood pressure")]
    assert quantities("A1C was 7.8 percent") == [("7.8", "%")]
