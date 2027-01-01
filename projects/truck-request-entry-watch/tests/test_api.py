import pytest
from fastapi.testclient import TestClient

from truckentry.api import create_app


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    with TestClient(create_app(tmp_path_factory.mktemp("app"))) as test:
        yield test


def run(client, **body):
    return client.post("/api/run", json=body)


def test_first_visit_shows_one_request_sent_to_a_person_with_its_place_marked(client):
    assert client.get("/health").status_code == 200
    body = run(client).json()
    assert body["figures"]["cases"] == 120
    assert body["shown"]["reasons"] and body["shown"]["marks"] and body["shown"]["entry"] is None
    assert body["later"] is None


def test_a_decision_enters_the_request_and_adds_a_case(client):
    shown = run(client).json()["shown"]
    answers = [{"id": shown["id"], "field": r["field"], "value": str(r["options"][-1]["value"])}
               for r in shown["reasons"]]
    body = run(client, decisions=answers).json()
    assert body["shown"]["decided"] and body["shown"]["entry"] and body["figures"]["cases"] == 121
    assert run(client).json()["figures"]["cases"] == 120


def test_a_typed_answer_that_cannot_be_right_is_refused_in_words(client):
    got = run(client, decisions=[{"id": "R-1001", "field": "vin", "value": "ABC"}])
    assert got.status_code == 422 and "check digit" in got.json()["detail"]
    assert run(client, decisions=[{"id": "R-1001", "field": "value", "value": "x" * 41}]).status_code == 422
    assert run(client, show="R-9999").status_code == 404
    assert client.get("/api/documents/R-1001.pdf").content.startswith(b"%PDF")
    assert client.get("/api/documents/world.pdf").status_code == 404


def test_six_weeks_later_and_the_client_system_being_down(client, monkeypatch):
    later = run(client, later=True).json()["later"]
    assert later["noticed"]["broker"] == "C" and later["to_correct"] and later["changed_page"]["marks"]
    monkeypatch.setattr("truckentry.api.Agent.enter", _fail)
    assert run(client, later=True).status_code == 424


def _fail(*_):
    import httpx

    raise httpx.ReadTimeout("late")
