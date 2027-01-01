"""The robot files each case once, and keeps the two kinds of failure apart."""
import pytest
from helpers import DEMO

from dispute_form import claims, pipeline, robot


def setup():
    screen = claims.Screen()
    return screen, robot.Robot(screen.handle, screen.token)


def record(key="v1-as_came"):
    return pipeline.run(DEMO["as_came"]), key


def test_files_reopens_and_compares_every_field():
    screen, bot = setup()
    r, key = record()
    result = bot.file(key, claims.form_values(r))
    assert result["compared"] == len(claims.LABELS) and result["opened"] == 1
    assert screen.count() == 1


def test_filing_again_does_not_open_a_second_case():
    screen, bot = setup()
    r, key = record()
    bot.file(key, claims.form_values(r))
    again = bot.file(key, claims.form_values(r))
    assert again["already"] and screen.count() == 1


def test_a_silent_screen_is_tried_again_at_most_twice():
    screen, bot = setup()
    screen.fail_posts = 99
    r, key = record()
    with pytest.raises(robot.TechnicalError):
        bot.file(key, claims.form_values(r))
    assert screen.posts == 3 and screen.count() == 0


def test_one_failure_then_success():
    screen, bot = setup()
    screen.fail_posts = 1
    r, key = record()
    assert bot.file(key, claims.form_values(r))["tries"] == 2


def test_saved_but_the_answer_got_lost_finds_the_case_first():
    screen, bot = setup()
    screen.lose_replies = 1
    r, key = record()
    result = bot.file(key, claims.form_values(r))
    assert screen.count() == 1 and screen.posts == 1 and result["compared"] == len(claims.LABELS)


def test_a_missing_fact_is_never_tried_again():
    screen, bot = setup()
    r, key = record()
    values = claims.form_values(r)
    values["Member number"] = ""
    with pytest.raises(robot.BusinessError):
        bot.file(key, values)
    assert screen.posts == 0


def test_a_saved_case_that_differs_is_a_business_failure():
    screen, bot = setup()
    r, key = record()
    bot.file(key, claims.form_values(r))
    other = dict(claims.form_values(r), Amount="$1.00")
    with pytest.raises(robot.BusinessError):
        bot.file(key, other)
    assert screen.count() == 1


def test_the_screen_takes_writes_only_from_the_robot():
    screen, _ = setup()
    status, _ = screen.handle("POST", "/claims/new", "key=x", "wrong")
    assert status == 403 and screen.count() == 0
