import pytest

from beyondsurvey import coder

BOOK = coder.parse_codebook("""
cost | Cost | asked | surprise bill*; cost*; too expensive
privacy | Privacy | asked | my data; privacy
listened | Not listened to | asked | didn't listen; brushed off
""")
Q, A = "interviewer", "respondent"


def origins(*turns, named=()):
    found = coder.read_interview([(i, who, text) for i, (who, text) in enumerate(turns, 1)], BOOK, set(named))
    return {k: v.origin for k, v in found.items()}


def test_said_by_the_respondent_first():
    assert origins((Q, "What lowers your trust?"), (A, "The surprise bills, every time.")) == {"cost": "own"}


def test_said_by_the_interviewer_first():
    assert origins((Q, "Do you worry about privacy?"), (A, "Privacy matters, sure.")) == {"privacy": "prompted"}


def test_a_bare_yes_to_a_named_reason_is_prompted():
    assert origins((Q, "Is privacy part of it?"), (A, "Yeah, I guess so.")) == {"privacy": "prompted"}


def test_a_no_to_a_named_reason_is_not_raised():
    assert origins((Q, "Is privacy part of it?"), (A, "No, not really.")) == {}


def test_the_interviewer_repeating_it_later_does_not_take_it_away():
    assert origins((Q, "Why?"), (A, "They brushed off my pain."), (Q, "Brushed off how?"),
                   (A, "She brushed off all of it.")) == {"listened": "own"}


def test_named_in_an_earlier_conversation_with_the_same_person():
    assert origins((Q, "Why?"), (A, "What they do with my data."), named={"privacy"}) == {"privacy": "prompted"}


@pytest.mark.parametrize("text", [
    "It's not about the cost for me.", "Cost wasn't the issue.", "I'm not worried about privacy.",
    "The cost has nothing to do with it."])
def test_a_reason_the_respondent_rules_out_is_not_raised(text):
    assert origins((Q, "Why?"), (A, text)) == {}


def test_ruling_one_out_does_not_hide_the_next():
    assert origins((Q, "Why?"), (A, "It's not about the cost, it's that she didn't listen.")) == {"listened": "own"}


def test_whole_words_and_word_endings():
    assert origins((Q, "Why?"), (A, "I like costumes and billing.")) == {"cost": "own"}  # cost* is the reader's choice
    assert origins((Q, "Why?"), (A, "It is my database.")) == {}


def test_curly_quotes_match():
    assert origins((Q, "Why?"), (A, "He didn’t listen.")) == {"listened": "own"}


@pytest.mark.parametrize("bad, says", [
    ("", "no reason"), ("cost | Cost | asked", "line 1"), ("cost | Cost | maybe | x y", "asked"),
    ("a | A | asked | *", "phrase"), ("a | A | asked | xx\na | B | asked | yy", "twice")])
def test_a_broken_codebook_names_the_line(bad, says):
    with pytest.raises(coder.CodebookError, match=says):
        coder.parse_codebook(bad)
