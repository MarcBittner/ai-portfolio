import time

import pytest
from fastapi.testclient import TestClient

from portalcheck.api import app
from portalcheck.records import HALFHOURS
from portalcheck.services import SERVICES


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def check(client, key):
    return client.post("/api/check", json={"halfhour": key}).json()


def test_page_and_health(client):
    assert client.get("/health").status_code == 200
    assert "Check this half hour" in client.get("/").text


def test_every_figure_leads_to_records(client):
    for key in HALFHOURS:
        data = check(client, key)
        for fig in {p["fig"] for para in data["report"] for p in para if isinstance(p, dict)}:
            found = client.get("/api/records", params={"halfhour": key, "fig": fig}).json()
            assert found["total"] > 0, (key, fig)


def test_the_portal_figure_counts_its_own_lines(client):
    data = check(client, "tue-0900")
    shown = next(p for para in data["report"] for p in para if isinstance(p, dict) and p["fig"] == "portal_bad")
    found = client.get("/api/records", params={"halfhour": "tue-0900", "fig": "portal_bad"}).json()
    assert shown["text"] == f"{found['total']:,}"
    assert all("service=portal" in line for line in found["lines"])


def test_each_half_hour_has_wording_whose_sentences_all_pass(client):
    for key in HALFHOURS:
        wording = check(client, key)["wording"]
        assert wording["sentences"] and wording["refused"] == [], key


def test_refused_release_then_mended_and_the_server_keeps_nothing(client):
    ask = {"halfhour": "tue-0900", "service": "documents"}
    assert client.post("/api/release", json=ask).json()["allowed"] is False
    assert client.post("/api/release", json={**ask, "rehearsed": True}).json()["allowed"] is True
    assert client.post("/api/release", json=ask).json()["allowed"] is False


def test_bad_input_is_refused_in_words(client):
    assert client.post("/api/check", json={"halfhour": "x" * 500}).status_code == 422
    assert client.post("/api/release", json={"halfhour": "tue-0900", "service": "x"}).status_code == 422
    assert client.get("/api/records", params={"halfhour": "tue-0900", "fig": "x"}).status_code == 422
    assert set(SERVICES) == {s["name"] for s in client.get("/api/start").json()["services"]}


def test_the_count_over_forty_half_hours(client):
    for _ in range(600):
        score = client.get("/api/score").json()
        if score["done"] == score["total"]:
            break
        time.sleep(0.1)
    assert (score["total"], score["right"], score["missed"], score["woken"]) == (40, 39, 1, 0)


def test_a_refused_release_never_rounds_the_hours_to_nothing(client):
    ask = {"halfhour": "tue-0900", "service": "orders"}
    assert "(0.4 hours left)" in client.post("/api/release", json=ask).json()["checks"][0]["why"]
