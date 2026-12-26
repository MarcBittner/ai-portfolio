"""A reader's own corrections, uploads and the second reader."""
import json

import pytest

from beyondsurvey import coder, intake, reader

BOOK = coder.parse_codebook("cost | Cost | asked | bill*\nprivacy | Privacy | asked | privacy\n"
                            "kin | Family | not asked | my mom")
WHO = "respondent,panel,order,weight,school\na,P1,interview_first,1.5,low\nb,P2,survey_first,1,high\n"
SURVEY = "respondent,topic,ticked\na,Doctors,\na,AI,privacy\nb,Doctors,cost; privacy\n"
TURNS = """respondent,topic,position,turn,speaker,text
a,Doctors,1,1,interviewer,Why?
a,Doctors,1,2,respondent,"Money, it is always money."
a,Doctors,1,3,interviewer,Do you worry about privacy?
a,Doctors,1,4,respondent,No.
a,AI,2,1,interviewer,Why?
a,AI,2,2,respondent,Privacy. And the bills.
b,Doctors,1,1,interviewer,Why?
b,Doctors,1,2,respondent,Nothing at all.
"""


def study():
    return intake.from_files(WHO, SURVEY, TURNS, BOOK)


def test_reads_three_tables_and_codes_them():
    s = study()
    rows = intake.rows(s, intake.code(s, BOOK), BOOK)
    assert [(r.person, r.topic, r.origin, r.ticked) for r in rows] == [
        ("a", "Doctors", {}, set()),
        ("a", "AI", {"privacy": "prompted", "cost": "own"}, {"privacy"}),  # named to this person one conversation ago
        ("b", "Doctors", {}, {"cost", "privacy"})]
    assert s.columns == {"school": ["high", "low"]}


def test_a_correction_changes_only_what_it_names():
    s = study()
    before = intake.code(s, BOOK)
    after = intake.code(s, BOOK, [
        intake.Change("a / Doctors", "cost", "add", 2), intake.Change("a / AI", "cost", "remove")], before)
    assert after["a / Doctors"]["cost"].origin == "own"
    assert "cost" not in after["a / AI"]
    assert "cost" not in before["a / Doctors"]
    assert after["b / Doctors"] is before["b / Doctors"]


def test_a_reason_added_after_the_interviewer_named_it_is_prompted():
    s = study()
    after = intake.code(s, BOOK, [intake.Change("a / Doctors", "privacy", "add", 4)])
    assert after["a / Doctors"]["privacy"].origin == "prompted"


def test_the_reader_can_say_the_interviewer_was_first():
    s = study()
    after = intake.code(s, BOOK, [intake.Change("a / AI", "cost", "prompted")])
    assert after["a / AI"]["cost"].origin == "prompted"


@pytest.mark.parametrize("which, old, new, says", [
    ("who", "interview_first", "first", "line 2: order"), ("who", "1.5", "nan", "line 2: weight"),
    ("who", "b,P2", "a,P2", "line 3"), ("who", "panel", "group", "column panel"),
    ("survey", "cost; privacy", "price", "line 4: 'price'"),
    ("turns", "1,2,respondent,Nothing", "1,1,respondent,Nothing", "line 9: this turn number"),
    ("turns", "b,Doctors,1,1", "z,Doctors,1,1", "line 8: respondent 'z'"),
    ("turns", '"Money, it is always money."', "Money, it is always money.", "line 3: the number of values")])
def test_a_broken_file_names_the_line(which, old, new, says):
    files = {"who": WHO, "survey": SURVEY, "turns": TURNS}
    files[which] = files[which].replace(old, new, 1)
    with pytest.raises(intake.DataError, match=says):
        intake.from_files(files["who"], files["survey"], files["turns"], BOOK)


def test_an_interview_without_survey_answers_is_left_out_and_counted():
    s = intake.from_files(WHO, SURVEY.replace("a,Doctors,\n", ""), TURNS, BOOK)
    assert (len(s.interviews), s.left_out) == (2, 1)


TALK = [(1, "interviewer", "Do you worry about privacy?"), (2, "respondent", "A bit. It's all about who gets rich."),
        (3, "interviewer", "Why?"), (4, "respondent", "They send   bills to my house.")]


def answer(*found):
    items = [dict(zip(("turn", "reason", "quote"), f, strict=True)) for f in found]
    return lambda messages: json.dumps({"found": items})


def test_a_model_finding_needs_its_words_in_that_turn():
    r = reader.second_reading(TALK, BOOK, answer(
        (4, "cost", "They send bills"), (2, "cost", "my insurance doubled"), (1, "privacy", "worry about privacy"),
        (2, "greed", "who gets rich"), (9, "cost", "bills"), (4, "kin", "to")))
    assert r["by"] == "model"
    assert r["found"] == [{"turn": 4, "reason": "cost", "quote": "They send bills"}]
    assert [x["why"] for x in r["refused"]] == [
        "these words are not in that turn", "that turn is the interviewer's", "this reason is not in the codebook",
        "there is no such turn", "the quote is too short to check"]


@pytest.mark.parametrize("reply", ["not json", "[]", '{"found": 3}', '{"found": [3]}', ""])
def test_a_useless_reply_falls_back_to_the_rules(reply):
    assert reader.second_reading(TALK, BOOK, lambda m: reply)["by"] == "rules"


def test_no_model_connected(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = reader.second_reading(TALK, BOOK)
    assert r["by"] == "rules"
    assert "No language model is connected" in r["why"]
    assert [u["turn"] for u in r["unread"]] == [2]  # "A bit" says yes to privacy, but the rest was not understood


def test_a_dead_address(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert "did not answer" in reader.second_reading(TALK, BOOK)["why"]


def people(turns, survey="respondent,topic,ticked\na,One,\na,Two,\na,Three,\n"):
    s = intake.from_files("respondent,panel,order,weight\na,P,interview_first,1\n", survey,
                          "respondent,topic,position,turn,speaker,text\n" + turns, BOOK)
    return {k: {r: f.origin for r, f in v.items()} for k, v in intake.code(s, BOOK).items()}


def test_an_interviewer_who_repeats_the_respondent_did_not_name_it_first():
    c = people("a,One,1,1,interviewer,Why?\na,One,1,2,respondent,The bills.\na,One,1,3,interviewer,What bills?\n"
               "a,Two,2,1,interviewer,Why?\na,Two,2,2,respondent,Again the bills.\n")
    assert c["a / Two"] == {"cost": "own"}


def test_a_name_from_a_conversation_without_survey_answers_still_counts():
    c = people("a,One,1,1,interviewer,Do bills worry you?\na,One,1,2,respondent,No.\n"
               "a,Two,2,1,interviewer,Why?\na,Two,2,2,respondent,The bills.\n", "respondent,topic,ticked\na,Two,\n")
    assert c["a / Two"] == {"cost": "prompted"}


def test_an_added_reason_can_be_marked_as_the_interviewers():
    after = intake.code(study(), BOOK, [intake.Change("a / Doctors", "cost", "add", 2),
                                        intake.Change("a / Doctors", "cost", "prompted")])
    assert after["a / Doctors"]["cost"].origin == "prompted"


def test_a_model_turn_number_that_is_no_number_falls_back_to_the_rules():
    reply = '{"found": [{"turn": Infinity, "reason": "cost", "quote": "They send bills"}]}'
    assert reader.second_reading(TALK, BOOK, lambda m: reply)["by"] == "rules"
