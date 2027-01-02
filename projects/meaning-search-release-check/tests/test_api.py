import pytest
from fastapi.testclient import TestClient

from meaningcheck import record
from meaningcheck.api import app, shop
from meaningcheck.engine import read
from meaningcheck.explain import explain

client = TestClient(app)


def test_zero_percent_releases_and_half_stops_on_a_named_search():
    zero = client.get("/api/check?meaning=0").json()
    assert (zero["result"], zero["worse"], zero["better"]) == ("release", 0, 0)
    half = client.get("/api/check?meaning=50").json()
    assert half["result"] == "stop"
    assert half["open"]["query"] in half["worse_searches"]
    assert "now stands above" in half["open"]["why"]["sentence"]
    assert sum(p["value"] for p in half["open"]["why"]["parts"]) == pytest.approx(half["open"]["why"]["gap"], abs=1e-6)


def test_a_typed_search_outside_the_sixty_gets_no_score():
    r = client.get("/api/search", params={"q": "something salty for the film"}).json()
    assert r["labelled"] is False and "verdict" not in r
    assert all(row["label"] is None for row in r["lists"]["both"])


def test_unknown_words_and_bad_input_recover():
    r = client.get("/api/search", params={"q": "zzzz qqqq"}).json()
    assert r["lists"]["both"] == [] and "No product" in r["why"]["sentence"]
    assert client.get("/api/search", params={"q": "x" * 81}).status_code == 422
    assert client.get("/api/check?meaning=55").status_code == 422
    assert client.get("/api/check?meaning=50").status_code == 200


def test_every_search_can_be_explained():
    for s in shop.searches:
        for meaning in (10, 50, 100):
            r = client.get("/api/search", params={"q": s["query"], "meaning": meaning}).json()
            assert r["why"]["sentence"]
    r = shop.rank("decaf coffee", {"meaning": 50})
    a, b = r["both"][-1], r["both"][0]
    assert explain(shop, r, a, b)["parts"]


def test_the_change_truth_is_what_the_needs_say():
    import make_change_truth

    assert make_change_truth.truth() == read("change_truth.json")


def test_the_record_counts_every_change_once():
    counts = record.run(shop)["counts"]
    assert sum(counts["design"]["check"][k] for k in ("bad", "good")) == 30
    assert sum(counts["aside"]["check"][k] for k in ("bad", "good")) == 10


def test_a_tie_is_called_a_tie():
    r = client.get("/api/search", params={"q": "something salty for the film"}).json()
    assert "same new score" in r["why"]["sentence"]
