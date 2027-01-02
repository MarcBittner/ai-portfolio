import pytest
from fastapi.testclient import TestClient

from price_odds.api import app
from price_odds.buyers import PRICES
from price_odds.report import chance_text, report

client = TestClient(app)


def press(price):
    return client.post("/api/quarter", json={"price": price})


def test_a_small_chance_is_never_shown_as_zero():
    assert chance_text(0.0) == "0 %"
    assert chance_text(1e-9) == "under 1 %"
    assert chance_text(0.0049) == "under 1 %"
    assert chance_text(0.5501) == "55 %"
    assert chance_text(0.99999) == "over 99 %"


def test_one_press_gives_all_five_prices_with_the_chosen_one_marked():
    out = press(30_000).json()
    assert [r["price"] for r in out["prices"]] == list(PRICES)
    assert [r["chosen"] for r in out["prices"]] == [False, False, True, False, False]
    assert sum(r["best_chance"] for r in out["prices"]) == 1
    assert sum(r["most_left"] for r in out["prices"]) == 1
    assert out["headline"].startswith("At $30,000 the chance of reaching $150,000 is ")
    assert out["lower"].startswith("If every chance is a third lower: ")
    assert len(out["buyers"]) == 24


def test_zero_chance_says_why_only_when_no_mix_reaches_the_target():
    assert "No mix of these buyers" in report(42_000)["why_zero"]
    for price in (18_000, 24_000, 30_000, 36_000):
        assert report(price)["why_zero"] == ""
    assert report(18_000)["chance"] == "under 1 %"


def test_what_holds_the_price_back_follows_the_numbers():
    assert report(30_000)["holds_kind"] == "buyers"
    assert "10 of 24 buyers said no" in report(30_000)["holds"]
    assert report(18_000)["holds_kind"] == "hours"
    assert "wait for the expert" in report(18_000)["holds"]


@pytest.mark.parametrize("price", PRICES)
def test_copied_plan_is_short_and_carries_all_three_prices(price):
    plan = report(price)["plan"]
    assert len(plan.splitlines()) <= 15
    for money in (price * 6 // 10, price, price * 18 // 10):
        assert f"${money:,}" in plan
    assert "None" not in plan and "null" not in plan


@pytest.mark.parametrize("body", [{"price": 20_000}, {"price": "30000"}, {"price": 3e4}, {}, [1]])
def test_a_price_outside_the_list_is_refused_by_name(body):
    res = client.post("/api/quarter", json=body)
    assert res.status_code == 422
    message = res.json()["error"]
    assert "price" in message
    for p in PRICES:
        assert str(p) in message


def test_health_and_page():
    assert client.get("/health").status_code == 200
    page = client.get("/").text
    assert "What should the new research service charge in its first quarter?" in page
    assert "Made-up buyers, prices and hours. Nothing is sent to anyone." in page


def test_no_money_is_claimed_from_buyers_who_said_no_when_none_did():
    assert report(18_000)["holds"].endswith("No buyer said no at this price.")
