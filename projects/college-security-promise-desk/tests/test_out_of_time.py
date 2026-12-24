"""When the solver finds nothing in time, the reader still gets a plan that keeps every limit, and is told so."""
import numpy as np
import pytest
from helpers import book, college, person, work

from promise import choose as module
from promise.choose import Choices, choose

ITEMS = [work("a", 12, to="2026-10-16"), work("b", 12, risk="high"), work("c", 8, set_by="law")]


@pytest.mark.parametrize("x", [None, np.nan])
def test_a_solver_that_gives_up_leaves_a_plan_that_fits(monkeypatch, x):
    class GaveUp:
        status = 1

    def give_up(c, **_):
        GaveUp.x = None if x is None else np.full(len(c), x)
        return GaveUp

    monkeypatch.setattr(module, "milp", give_up)
    plan = choose(book([person()], [college()], ITEMS), Choices())
    assert not plan.proven
    # Law first, then the riskier contract date. The third takes its later date.
    assert {r.id: r.status for r in plan.rows} == {"a": "moved", "b": "on time", "c": "on time"}
    assert all(w <= 20 + 1e-6 for w in plan.weeks["Ana"])


def test_a_question_without_an_answer_is_not_answered_with_no(monkeypatch):
    class GaveUp:
        status, x = 1, None

    monkeypatch.setattr(module, "milp", lambda *_, **__: GaveUp)
    with pytest.raises(module.InputError, match="too large"):
        choose(book([person()], [college()], ITEMS), Choices(), must="a")
