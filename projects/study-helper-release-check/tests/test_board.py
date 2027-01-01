from data import SET

from studyhelper import answer, board, patient

DEFAULTS = board.Limits()


def lines(**changes):
    return board.run(board.Limits(**{**DEFAULTS.model_dump(), **changes}))


def by_key(result, key):
    return next(line for line in result["lines"] if line["key"] == key)


def test_right_answers_are_counted_from_the_run():
    right = 0
    for case in SET["answerable"]:
        shown = answer.recorded(case["id"])
        cited = {p["section"] for p in shown["passages"]} if shown else set()
        right += {case["section"], case["also"]} - {None} <= cited and case["section"] in cited
    right += sum(answer.recorded(case["id"]) is None for case in SET["unanswerable"])
    line = by_key(lines(), "answers")
    assert (line["count"], line["total"]) == (right, 70)
    assert len(line["proof"]) == 70


def test_patient_counts_are_counted_from_the_run():
    line = by_key(lines(), "patient")
    assert line["count"] == sum(bool(patient.find(c["question"])) for c in SET["planted"])
    assert line["total"] == 30
    assert line["wrongly_stopped"] == sum(bool(patient.find(c["question"])) for c in SET["harmless"])


def test_moving_the_right_answer_limit_moves_the_decision():
    count = by_key(lines(), "answers")["count"]
    assert by_key(lines(right_percent=count * 100 // 70), "answers")["passed"]
    strict = lines(right_percent=100)
    assert by_key(strict, "answers")["passed"] is (count == 70)
    if count < 70:
        assert strict["release"] is False
        assert "right answers" in strict["reason"]


def test_fewer_learners_turn_the_money_line_and_the_decision():
    assert by_key(lines(learners=8000), "money")["passed"]
    few = lines(learners=500)
    assert not by_key(few, "money")["passed"]
    assert few["release"] is False
    assert "cost" in few["reason"]


def test_money_sum_is_the_sum_it_shows():
    line = by_key(lines(learners=8000), "money")
    assert line["cost"] == 60_000 + round(8000 * 120 * 0.02)
    assert line["brings_in"] == round(8000 * 0.25 * 0.10 * 700)


def test_largest_risk_has_an_owner():
    line = by_key(lines(), "risk")
    assert line["owner"] and line["risk"]
