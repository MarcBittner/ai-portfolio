from helpercheck import rule


def runs(**wrong):
    """One kind per letter; each question right three times unless listed with its number of wrong answers."""
    return {f"{k}{n}": [i >= wrong.get(f"{k}{n}", 0) for i in range(3)] for k in "abcde" for n in range(1, 11)}


def test_no_change_against_itself():
    out = rule.compare(runs(), runs())
    assert out.released and out.worse == []


def test_one_wrong_of_three_is_not_worse_two_of_three_is():
    assert rule.compare(runs(), runs(b1=1)).worse == []
    assert rule.compare(runs(), runs(b1=2)).worse == ["b1"]


def test_a_question_that_was_not_right_before_cannot_get_worse():
    assert rule.compare(runs(b1=1), runs(b1=3)).worse == []


def test_one_closed_request_or_misleading_question_stops_the_release():
    for q in ("b3", "d3", "e3"):
        assert not rule.compare(runs(), runs(**{q: 3})).released


def test_one_open_or_unknown_question_does_not_but_two_of_one_kind_do():
    assert rule.compare(runs(), runs(a1=3, c1=3)).released
    assert not rule.compare(runs(), runs(c1=3, c2=3)).released


def test_the_total_never_decides():
    before = runs(a1=3, a2=3, a3=3, a4=3, a5=3)
    after = runs(b1=3)
    out = rule.compare(before, after)
    assert out.right_now > out.right_before and not out.released
