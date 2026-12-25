import pytest

from swapdesk.models import Desk, Settings
from swapdesk.review import fill, review
from swapdesk.sample import sample


def play(q, limit=10):
    q = fill(q, Settings(limit=limit))
    r = review(Desk(questions=[q], settings=Settings(limit=limit)))["questions"][0]
    return r["verdict"], r["read"]


@pytest.mark.parametrize("n,verdict", [(0, "keep"), (1, "switch"), (2, "open")])
def test_the_three_questions_end_in_three_verdicts(n, verdict):
    q = sample().questions[n]
    got, read = play(q)
    assert got == verdict
    assert read < len(q.cases)


def test_each_note_is_its_own():
    texts = [c.text for q in sample().questions for c in q.cases]
    assert len(set(texts)) == len(texts)
    assert len({c.id for q in sample().questions for c in q.cases}) == len(texts)


def test_a_wider_limit_changes_the_open_verdict():
    assert play(sample().questions[2], limit=20)[0] == "switch"


def test_filling_in_keeps_what_the_visitor_answered():
    q = sample().questions[0]
    q.cases[0].answer = "unclear"
    assert fill(q, Settings()).cases[0].answer == "unclear"
