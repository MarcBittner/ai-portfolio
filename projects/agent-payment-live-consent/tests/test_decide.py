"""The rule: one clear failure ends it, a missing answer is never a yes, order of arrival changes nothing."""
import random

from liveyes.decide import CHECKS, Session

NAMES = [c for c, _ in CHECKS]


def play(answers, order):
    s = Session()
    for name in order:
        if name in answers:
            s.answer(name, answers[name])
    s.expire()
    return s.verdict


def test_all_pass_is_approved():
    assert play(dict.fromkeys(NAMES, "pass"), NAMES) == "approved"


def test_one_failure_ends_at_once_and_cancels_the_rest():
    s = Session()
    s.answer("picture", "fail")
    assert s.verdict == "refused"
    assert s.pending() == []
    s.answer("live", "pass")
    assert "live" not in s.answers


def test_a_missing_answer_is_never_a_yes():
    for missing in NAMES:
        s = Session()
        for name in NAMES:
            if name != missing:
                s.answer(name, "pass")
        assert s.verdict is None
        s.expire()
        assert s.verdict == "held"
        s.answer(missing, "pass")
        assert s.verdict == "held"


def test_pressure_holds_but_a_failure_still_refuses():
    assert play(dict.fromkeys(NAMES, "pass") | {"pressure": "hold"}, NAMES) == "held"
    both = dict.fromkeys(NAMES, "pass") | {"pressure": "hold", "identity": "fail"}
    assert play(both, ["pressure", *NAMES]) == play(both, ["identity", *NAMES]) == "refused"


def test_500_random_orders_give_the_same_verdict():
    rng = random.Random(7)
    for _ in range(40):
        answers = {n: rng.choice(["pass", "pass", "fail", "hold", None]) for n in NAMES}
        answers = {k: v for k, v in answers.items() if v}
        expected = play(answers, NAMES)
        for _ in range(500):
            order = rng.sample(NAMES, len(NAMES))
            assert play(answers, order) == expected


def test_a_restored_session_asks_only_what_is_unanswered():
    s = Session()
    s.answer("live", "pass")
    s.answer("pressure", "hold")
    r = Session.restore(s.state())
    assert r.pending() == ["picture", "identity", "consent"]
    for name in r.pending():
        r.answer(name, "pass")
    assert r.verdict == "held"
