from studyhelper import answer, corpus

GOOD = "assign separate codes for both the left and right side"


def test_quote_must_be_in_the_section_letter_by_letter():
    assert corpus.has_quote("I.B.13", GOOD)
    assert not corpus.has_quote("I.B.13", GOOD.replace("left", "lef t"))
    assert not corpus.has_quote("I.B.13", GOOD.capitalize())
    assert not corpus.has_quote("I.B.12", GOOD)
    assert not corpus.has_quote("I.Z.1", GOOD)
    assert not corpus.has_quote("I.B.13", "a")


def record(**changes):
    base = {"answerable": True, "section": "I.B.13", "quote": GOOD, "answer": "Assign a code for each side."}
    return {**base, **changes}


def test_answer_with_a_real_quote_is_shown():
    shown = answer.check(record())
    assert shown["passages"][0]["section"] == "I.B.13"
    assert shown["passages"][0]["quote"] == GOOD
    assert shown["passages"][0]["last_year"] is None


def test_answer_with_an_invented_quote_is_not_shown():
    assert answer.check(record(quote="assign one code for the worse side only")) is None


def test_invented_second_quote_also_blocks_the_answer():
    assert answer.check(record(exception_section="I.C.7.a.2", exception_quote="report both eyes twice over")) is None


def test_answer_naming_a_code_outside_its_passages_is_not_shown():
    assert answer.check(record(answer="Assign H99.9 for each side.")) is None


def test_long_answer_is_not_shown():
    assert answer.check(record(answer="One. Two. Three. Four.")) is None


def test_a_rule_that_changed_is_answered_from_the_new_text_and_shows_the_old():
    shown = answer.ask(question_id="genetic")
    passage = shown["passages"][0]
    assert shown["status"] == "answered" and passage["section"] == "I.C.17"
    assert "genetic disorder" in passage["quote"]
    assert passage["last_year"] in corpus.PREVIOUS["I.C.17"]["text"]
    assert "chromosomal abnormality is documented" in passage["last_year"]
    assert "genetic disorder" not in passage["last_year"]
