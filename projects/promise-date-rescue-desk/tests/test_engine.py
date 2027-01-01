"""Every expected number here was worked out on paper, with estimates that hold exactly unless a test says otherwise."""
from datetime import date

import numpy as np
import pytest

from rescuedesk import engine
from rescuedesk.model import Plan, due_index, to_date, to_index

MON = date(2027, 1, 11)


def plan(items, *, people=None, **more):
    base = {
        "today": MON, "review_days": 0.5, "support_share": 0.6, "learning_factor": 1.5,
        "people": people or [{"name": "A", "knows": ["x"]}, {"name": "B", "knows": ["x"]}],
        "promises": [{"id": "P", "name": "Promise", "to": "Credit", "due": "2027-01-15"}],
        "history": [{"estimate": 1, "actual": 1}] * 10,
        "past_handovers": [{"team": "Data", "days_late": 0}] * 6,
        "items": [{"promise": "P", "area": "x", "owner": "A", "reviewer": "B", "title": i["id"], **i} for i in items],
    }
    return Plan.model_validate({**base, **more})


def finish(p, runs=8):
    out = engine.simulate(p, engine.draw(p, runs))
    return {i.id: sorted({int(x) for x in out.item_finish(i.id)}) for i in p.items}


def test_working_days_skip_the_weekend():
    assert to_index(MON, date(2027, 1, 15)) == 4
    assert to_index(MON, date(2027, 1, 18)) == 5
    assert to_index(MON, date(2027, 1, 16)) == 5, "a handover on Saturday can be used on Monday"
    assert due_index(MON, date(2027, 1, 16)) == 4, "a promise for Saturday has to be met on Friday"
    assert to_date(MON, 5) == date(2027, 1, 18)
    assert to_date(date(2027, 1, 13), 3) == date(2027, 1, 18)
    assert all(to_index(MON, to_date(MON, n)) == n for n in range(-20, 200))


def test_three_days_of_work_then_review_ends_on_thursday():
    # Mon Tue Wed build, Thu review.
    assert finish(plan([{"id": "a", "days": 3}])) == {"a": [3]}


def test_a_review_goes_before_the_reviewers_own_work():
    # a: A builds Mon, B reviews half of Tue. b: B builds Mon, half of Tue, Wed, half of Thu (3 days), A reviews Fri.
    p = plan([{"id": "a", "days": 1}, {"id": "b", "days": 3, "owner": "B", "reviewer": "A"}])
    assert finish(p) == {"a": [1], "b": [4]}


def test_one_person_takes_the_list_from_the_top_and_moves_on_when_blocked():
    # a waits for Thursday (index 3). A does b on Mon and Tue, then a on Thu, review Fri.
    p = plan([{"id": "a", "days": 1, "handover": "h"}, {"id": "b", "days": 2}],
             handovers=[{"id": "h", "what": "events", "team": "Data", "due": "2027-01-14"}])
    assert finish(p) == {"a": [4], "b": [2]}


def test_an_item_waits_until_the_one_before_it_is_reviewed():
    # a: Mon, review Tue. b: Wed, review Thu.
    assert finish(plan([{"id": "a", "days": 1}, {"id": "b", "days": 1, "after": ["a"]}])) == {"a": [1], "b": [3]}


def test_support_duty_takes_its_share_and_days_away_take_everything():
    # A has 0.4 of each day in week one: 2.0 days by Friday, review on Monday.
    week = [{"monday": "2027-01-11", "person": "A"}]
    assert finish(plan([{"id": "a", "days": 2}], support=week)) == {"a": [5]}
    people = [{"name": "A", "knows": ["x"], "away": [{"start": "2027-01-11", "end": "2027-01-13"}]},
              {"name": "B", "knows": ["x"]}]
    # away Mon to Wed, build Thu Fri, review Mon.
    assert finish(plan([{"id": "a", "days": 2}], people=people)) == {"a": [5]}


def test_an_area_that_is_new_to_someone_takes_longer_for_building_and_for_review():
    people = [{"name": "A", "knows": []}, {"name": "B", "knows": []}]
    # 2 x 1.5 = 3 days, then a review of 1 x 1.5 over two days.
    assert finish(plan([{"id": "a", "days": 2}], people=people, review_days=1)) == {"a": [4]}


def test_the_chance_is_the_share_of_past_overruns_that_still_fit():
    # 2 days fit by Thursday at ratio 1 and 1.5 (review Thu at the latest), at ratio 2 the review falls on Friday.
    # Due Thursday: two of the three ratios fit.
    history = [{"estimate": 1, "actual": r} for r in (1, 1.5, 2)] * 4
    p = plan([{"id": "a", "days": 2}], history=history,
             promises=[{"id": "P", "name": "Promise", "to": "Credit", "due": "2027-01-14"}])
    out = engine.simulate(p, engine.draw(p, 8000))
    assert engine.chance(p, out, "P") == pytest.approx(200 / 3, abs=2)


def test_a_short_history_gives_a_wider_forecast_than_a_long_one():
    def spread(copies):
        ratios = [1, 1, 1, 1, 1, 1, 1, 2] * copies
        p = plan([{"id": str(n), "days": 2} for n in range(12)], history=[{"estimate": 1, "actual": r} for r in ratios])
        done = engine.simulate(p, engine.draw(p, 3000)).promise_finish("P")
        return float(np.percentile(done, 95) - np.percentile(done, 5))
    assert spread(1) > spread(10)


def test_too_few_finished_items_use_the_stated_default():
    p = plan([{"id": "a", "days": 2}], history=[{"estimate": 1, "actual": 1}] * 7)
    assert engine.ratios(p) == (list(engine.DEFAULT_RATIOS), "default")
    assert engine.ratios(plan([{"id": "a", "days": 2}]))[1] == "own"


def test_lateness_comes_from_that_teams_own_record():
    past = [{"team": "Data", "days_late": n} for n in (0, 0, 5, 5)] + [{"team": "Payments", "days_late": 60}] * 4
    p = plan([{"id": "a", "days": 1, "handover": "h"}], past_handovers=past,
             handovers=[{"id": "h", "what": "events", "team": "Data", "due": "2027-01-12"}])
    assert set(engine.draw(p, 500).arrival["h"]) == {1, 6}


def test_a_handover_that_is_already_overdue_does_not_count_as_arrived():
    # Due four days ago. Only the cases later than four days are still possible: 6 late is two days from now.
    past = [{"team": "Data", "days_late": n} for n in (0, 1, 2, 6)]
    hand = {"id": "h", "what": "events", "team": "Data", "due": "2027-01-05"}
    p = plan([{"id": "a", "days": 1, "handover": "h"}], past_handovers=past, handovers=[hand])
    assert set(engine.draw(p, 200).arrival["h"]) == {2}
    p = plan([{"id": "a", "days": 1, "handover": "h"}], past_handovers=past, handovers=[{**hand, "arrived": True}])
    assert set(engine.draw(p, 200).arrival["h"]) == {0}


def test_the_date_that_holds_is_the_first_day_with_enough_runs():
    days = np.array([3, 3, 3, 3, 4, 4, 5, 5, 9, 20])
    assert engine.safe_day(days, 80) == 5
    assert engine.safe_day(days, 90) == 9


@pytest.mark.parametrize("change, words", [
    ({"items": [{"id": "a", "days": 1, "after": ["b"]}, {"id": "b", "days": 1, "after": ["a"]}]}, "circle"),
    ({"items": [{"id": "a", "days": 1, "owner": "Zed"}]}, "not in the squad"),
    ({"items": [{"id": "a", "days": 1, "reviewer": "A"}]}, "cannot review their own work"),
])
def test_a_broken_plan_names_the_row(change, words):
    with pytest.raises(ValueError, match=words):
        plan(**change)
