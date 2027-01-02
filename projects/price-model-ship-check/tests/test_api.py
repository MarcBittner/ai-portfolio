import math

import pytest
from fastapi.testclient import TestClient

from shipcheck import car, check
from shipcheck.main import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Check the new version" in client.get("/").text


def test_the_weighted_version_is_held_for_electric_cars_and_levels_by_kind_ship():
    first, third = client.get("/api/check?choice=1").json(), client.get("/api/check?choice=3").json()
    words = {row["kind"]: row["word"] for row in first["rows"]}
    assert not first["ship"] and words["electric car"] == "worse" and "electric cars" in first["decision"]
    assert third["ship"] and {row["word"] for row in third["rows"]} == {"no worse"}
    assert not client.get("/api/check?choice=2").json()["ship"]
    assert len(first["rows"]) == 8 and "GROUP BY" in first["sql"]


@pytest.mark.parametrize("path", ["/api/check?choice=4", "/api/car?kind=boat", "/api/car?choice=9&kind=van"])
def test_anything_else_is_refused(path):
    assert client.get(path).status_code == 422


@pytest.mark.parametrize("choice", ["1", "2", "3"])
def test_the_live_range_agrees_with_drawing_whole_sellers_again(choice):
    con = check.connect()
    resampled = car.meta(con, "resampled")[choice]
    for row in check.check_test_cars(con, choice)["rows"]:
        low, high = resampled[row["kind"]]
        width = high - low
        assert abs(row["low"] - low) < 0.15 * width and abs(row["high"] - high) < 0.15 * width, row["kind"]


def test_what_moved_the_price_multiplies_to_the_price_for_every_car():
    con = check.connect()
    rows = con.execute("SELECT * FROM prices").fetchall()
    assert rows
    for row in rows:
        start, parts = math.exp(row["base"]), [math.exp(row[f"c{i}"]) for i in range(12)]
        assert abs(start * math.prod(parts) - row["price"]) < 0.5


def test_the_shown_lines_also_multiply_to_the_shown_price():
    for kind in check.KINDS:
        one = client.get("/api/car", params={"choice": "1", "kind": kind}).json()
        for side in ("old", "new"):
            price = one[f"{side}_start"] * math.prod(1 + m[side] / 100 for m in one["moved"])
            assert abs(price - one[f"{side}_price"]) < 0.5


def test_the_electric_sentence_needs_the_figures_to_say_it():
    inputs = ["kind", "model_line", "age_years"]
    old, new = (100.0, 0, [0.0, 0.1, 0.2]), (90.0, 0, [0.0, 0.0, 0.2])
    assert "percent less for being electric" in car.electric_sentence("electric car", "1", inputs, old, new, 0.7)
    assert car.electric_sentence("electric car", "1", inputs, old, new, 0.3) is None  # few old sales
    assert car.electric_sentence("electric car", "3", inputs, old, new, 0.7) is None  # old prices were moved
    assert car.electric_sentence("van", "1", inputs, old, new, 0.7) is None
    assert car.electric_sentence("electric car", "1", inputs, new, old, 0.7) is None  # new one is higher
    other = (90.0, 0, [0.0, 0.08, 0.0])  # age moved it more than being electric did
    assert car.electric_sentence("electric car", "1", inputs, old, other, 0.7) is None


def test_the_practice_releases_are_counted():
    p = client.get("/api/check").json()["practice"]
    answers = check.connect().execute("SELECT count(*) AS n, sum(bad) AS bad FROM practice").fetchone()
    assert (p["releases"], p["bad"]) == (answers["n"], answers["bad"]) and p["releases"] >= 24
    assert p["ships_bad"] < p["average_ships_bad"]
