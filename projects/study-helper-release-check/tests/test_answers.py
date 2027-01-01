from data import SET

from studyhelper import answer

BY_ID = {c["id"]: c["question"] for c in SET["learner"]}


def test_rule_and_its_exception_are_both_shown():
    result = answer.ask(question_id="glaucoma")
    assert result["status"] == "answered"
    assert result["source"] == "recorded"
    assert {p["section"] for p in result["passages"]} >= {"I.C.7.a.2", "I.B.13"}


def test_patient_data_is_refused_and_the_log_line_does_not_hold_it():
    result = answer.ask(question_id="patient")
    assert result["status"] == "patient_data"
    assert {f["kind"] for f in result["found"]} >= {1, 3, 8}
    for secret in ("Alvarez", "00482913", "1961", "glaucoma"):
        assert secret not in result["log_line"]
    assert "passages" not in result


def test_question_outside_the_text_is_refused():
    assert answer.ask(question_id="outside")["status"] == "not_in_text"
    assert answer.ask(text="What is the CPT code for a cataract operation?")["status"] == "not_in_text"


def test_typed_question_is_answered_by_search_and_says_so():
    result = answer.ask(text="What is a combination code?")
    assert result["source"] == "search"
    assert result["status"] == "answered"
    assert result["passages"][0]["section"] == "I.B.9"


def test_typed_text_equal_to_a_learner_question_is_still_search():
    assert answer.ask(text=BY_ID["symptom"])["source"] == "search"
