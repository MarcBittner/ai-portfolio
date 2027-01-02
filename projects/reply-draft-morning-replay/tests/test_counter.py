"""The hand-written answers agree with a second, separate count from order and page."""

from conftest import load

from draftmorning.counter import right_answers


def norm(rows):
    return sorted((r["order"], r["action"], round(r["amount"], 2)) for r in rows)


def test_hand_answers_match_second_count(pages):
    rows = load("messages.json") + load("heldout.json")
    wrong = {r["id"]: (norm(r["answer"]), norm(right_answers(r, pages))) for r in rows}
    assert {k: v for k, v in wrong.items() if v[0] != v[1]} == {}
