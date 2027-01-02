from datetime import date

import pytest
from conftest import KEY

from closingcheck import history, reading, schedule

TODAY = date(2027, 1, 4)


def run(folder, choice="A", past=None):
    return schedule.work_out(folder, reading.PatternReader().read(folder), choice, past or history.deals(), TODAY)


def test_replaying_choice_a_gives_back_the_record():
    for deal in history.deals():
        assert schedule.replay(deal, "A").closed == deal.closed


def test_items_and_closing_day_are_worked_out_together(shown):
    # Good until the day after the planned closing, so only the later expected closing can catch it.
    shown.replace("title-commitment", "June 1, 2027", "March 2, 2027")
    out = run(shown)
    assert out.closing > date(2027, 3, 2)
    assert "stale:title-commitment" in {i.key for i in out.result.items}
    assert out.rounds >= 2


def test_the_rounds_have_a_limit(shown, monkeypatch):
    monkeypatch.setattr(schedule, "ROUND_LIMIT", 1)
    shown.replace("title-commitment", "June 1, 2027", "March 2, 2027")
    with pytest.raises(schedule.DidNotSettle):
        run(shown)


def test_swapping_a_paper_changes_the_request_and_the_day(shown):
    before = run(shown)
    shown.replace("grid-amendment", "limited to 40 MW", "limited to 50 MW")
    shown.replace("county-permit", "Permit holder: Bluecrane Energy Development, LLC.",
                  "Permit holder: Juniper Flats Storage, LLC.")
    after = run(shown)
    assert {i.key for i in after.result.items} == set(KEY["real"]) - {"grid:grid-amendment", "name:county-permit"}
    assert after.closing < before.closing


def test_asking_at_once_asks_for_things_that_would_have_come_anyway():
    a, b, c = (schedule.summary(history.deals(), x) for x in "ABC")
    assert b.needless > a.needless
    assert b.days < a.days
    assert c.days <= b.days


def test_the_marked_step_follows_the_events():
    past = history.deals()
    first = schedule.strip(past)
    assert first.holding.saved > 0
    slow = history.deals()
    for deal in slow:
        for ev in deal.events:
            if ev.step == 2:
                ev.stretch(ev.look + 200)
    assert schedule.strip(slow).holding.number == 2
    assert first.holding.number != 2


def test_longest_step_comes_from_the_sql_file():
    strip = schedule.strip(history.deals())
    assert len(strip.steps) == 8
    assert strip.longest.days == max(s.days for s in strip.steps)
    assert "SELECT" in (schedule.SQL_FILE).read_text().upper()
