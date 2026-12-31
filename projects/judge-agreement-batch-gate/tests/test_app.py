import pytest
from fastapi.testclient import TestClient

from agreegate.app import app

client = TestClient(app)


def check(**params):
    r = client.get("/api/check", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def test_first_check_holds_the_batch():
    d = check()
    assert d["verdict"] == "hold"
    assert d["limit"] == 0.667
    assert d["score"] == 0.558
    assert (d["kept"], d["sent_back"], d["total"]) == (60, 0, 60)
    gaps = [c["gap"] for c in d["furthest"]]
    assert len(gaps) == 5 and gaps == sorted(gaps, reverse=True)


def test_sending_the_five_back_recovers_the_batch_and_states_the_cost():
    before = check()
    after = check(sent=5)
    assert after["verdict"] == "deliver" and after["score"] == 0.674
    assert (after["kept"], after["sent_back"]) == (55, 5)
    gone = {c["number"] for c in before["furthest"]}
    assert not gone & {c["number"] for c in after["furthest"]}


def test_a_stricter_limit_costs_more_comparisons():
    d = check(limit=0.8)
    assert d["verdict"] == "hold"
    assert d["need_to_send_back"] == 15
    assert check(limit=0.8, sent=10)["verdict"] == "hold"
    assert check(limit=0.8, sent=15)["verdict"] == "deliver"


def test_a_looser_limit_delivers_without_losing_anything():
    d = check(limit=0.55)
    assert d["verdict"] == "deliver" and d["need_to_send_back"] == 0


@pytest.mark.parametrize("query", ["sent=3", "sent=-5", "sent=50", "sent=x", "limit=0.1", "limit=1", "limit=nan"])
def test_values_outside_the_page_are_refused(query):
    assert client.get(f"/api/check?{query}").status_code == 422


def test_one_visitor_does_not_change_what_another_sees():
    first = check()
    check(sent=20, limit=0.8)
    assert check() == first


def test_health_page_and_no_internal_keys():
    assert client.get("/health").status_code == 200
    page = client.get("/")
    assert page.status_code == 200 and "Check this batch" in page.text
    assert "key" not in check()["furthest"][0]
    for path in ("/app.js", "/style.css"):
        assert client.get(path).status_code == 200
