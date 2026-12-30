from datetime import date

from fastapi.testclient import TestClient

from foldin import core
from foldin.api import app

client = TestClient(app)


def row(out, key):
    return next(r for r in out["rows"] if r["id"] == key)


def test_moving_a_contract_saves_from_its_end_date_and_adds_our_seats():
    before = core.plan(["redwood"], {})
    after = core.plan(["redwood"], {"r-fsm": {"action": "retire", "move": date(2027, 3, 11)}})
    saved = 38_400 * core.share_of_year(date(2027, 4, 1))
    seats = 34 * 780 * core.share_of_year(date(2027, 3, 11))
    assert after["budget"]["opex"]["forecast"] - before["budget"]["opex"]["forecast"] == round(seats - saved)
    assert after["budget"]["capex"]["forecast"] - before["budget"]["capex"]["forecast"] == 9_000


def test_a_passed_notice_date_means_another_year():
    out = core.plan(["summit"], {"s-phone": {"action": "retire"}})
    r = row(out, "s-phone")
    assert r["missed"] and r["ends"] == "2028-01-20"
    assert r["opex_change"] >= 0


def test_a_move_after_the_contract_ends_is_blocked_and_changes_nothing():
    before = core.plan(["redwood"], {})
    out = core.plan(["redwood"], {"r-fsm": {"action": "retire", "move": date(2027, 4, 2)}})
    assert "before this move" in row(out, "r-fsm")["problem"]
    assert out["budget"] == before["budget"]


def test_no_moves_in_a_freeze_window():
    out = core.plan(["redwood"], {"r-m365": {"action": "retire", "move": date(2027, 6, 10)}})
    assert "peak inspection" in row(out, "r-m365")["problem"]


def test_suggested_moves_are_never_blocked():
    everything = {k: {"action": "retire"} for k in core.THEIRS}
    assert not [r["problem"] for r in core.plan(list(core.BUSINESSES), everything)["rows"] if r["problem"]]


def test_api_names_the_bad_field():
    r = client.post("/api/plan", json={"businesses": ["redwood"], "choices": {"s-fsm": {"action": "retire"}}})
    assert r.status_code == 422 and r.json()["detail"].startswith("choices:")
    assert client.post("/api/plan", json={"businesses": ["nobody"]}).json()["detail"].startswith("businesses:")
    assert client.post("/api/plan", json={"businesses": []}).status_code == 200


def test_report_heading_adds_no_period_after_a_name_that_has_one():
    for chosen in (["redwood"], list(core.BUSINESSES)):
        assert ".." not in core.plan(chosen, {})["report"]
