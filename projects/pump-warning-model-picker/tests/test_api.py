import pytest
from fastapi.testclient import TestClient

from pumppick.api import create_app


@pytest.fixture(scope="module")
def client(built):
    with TestClient(create_app(built)) as c:
        yield c


def ask(client, **kw):
    params = {"alarms": 6, "seen": 6, "ms": 20} | kw
    r = client.get("/api/answer", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def test_health(client):
    assert client.get("/health").status_code == 200


def test_first_limits_give_one_recommendation_in_two_sentences(client):
    first = client.get("/api/case").json()["first"]
    out = ask(client, **first)
    assert out["pick"]
    assert len(out["reason"]) == 2
    assert [m["name"] for m in out["models"]] and len(out["models"]) == 3
    for m in out["models"]:
        assert m["seen_lo"] <= m["seen"] <= m["seen_hi"]
        assert m["alarms_lo"] <= m["alarms"] <= m["alarms_hi"]
        assert m["ms"] > 0 and m["kb"] > 0


def test_limits_nobody_meets_name_what_has_to_give_and_the_way_back_works(client):
    out = ask(client, alarms=1, seen=10, ms=20)
    assert out["pick"] is None
    assert out["gives"]
    give = out["gives"][0]
    again = ask(client, **({"alarms": 1, "seen": 10, "ms": 20} | {give["limit"]: give["to"]}))
    assert again["pick"]


def test_tour_values_do_what_the_tour_says(client):
    case = client.get("/api/case").json()
    first = ask(client, **case["first"])
    changed = ask(client, **case["tour"]["changed"])
    nobody = ask(client, **case["tour"]["nobody"])
    assert changed["pick"] and changed["pick"] != first["pick"]
    assert nobody["pick"] is None and nobody["gives"]


@pytest.mark.parametrize(
    "bad", [{"alarms": 0}, {"alarms": 999}, {"seen": 11}, {"ms": -1}, {"ms": "abc"}]
)
def test_limits_outside_the_sliders_are_refused(client, bad):
    r = client.get("/api/answer", params={"alarms": 6, "seen": 6, "ms": 20} | bad)
    assert r.status_code == 422
