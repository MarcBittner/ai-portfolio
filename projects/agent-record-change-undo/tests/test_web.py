import pytest
from starlette.testclient import TestClient

from recordgate import web


@pytest.fixture
def client():
    return TestClient(web.app)


def post(client, path, **data):
    return client.post(f"/api/{path}", json=data)


def find(state, company, key):
    return next(p for p in state["waiting"] if p["company"] == company and p["key"] == key)


def test_health(client):
    assert client.get("/health").status_code == 200


def test_the_tour_with_its_refusal_and_recovery(client):
    state = client.get("/api/state").json()["state"]
    assert len(state["waiting"]) == 6 and state["log"] == []
    industry = find(state, "Quillfen Freight", "industry")
    mailing = find(state, "Quillfen Freight", "mailing")
    refused = post(client, "approve", id=mailing["id"])
    assert refused.status_code == 409 and "payments" in refused.json()["error"]

    state = post(client, "approve", id=industry["id"]).json()["state"]
    assert [a["reads"] for a in state["result"]["agents"]] == ["Logistics", "Logistics"]
    assert len(state["log"]) == 1
    assert post(client, "approve", id=industry["id"]).status_code == 409

    post(client, "import")
    assert post(client, "approve", id=mailing["id"]).status_code == 200
    seen = post(client, "undo/preview", id=industry["id"]).json()["preview"]
    assert seen["built_on"][0]["company"] == "Quillfen Freight"
    state = post(client, "undo", id=industry["id"], also=seen["also"], version=seen["version"]).json()["state"]
    quillfen = state["companies"][0]
    assert (quillfen["industry"], quillfen["mailing"]) == ("Other", "no")


def test_visitors_do_not_see_each_other_and_reset_brings_back_the_first_visit(client):
    first = client.get("/api/state").json()["state"]
    post(client, "approve", id=find(first, "Quillfen Freight", "industry")["id"])
    other = TestClient(web.app).get("/api/state").json()["state"]
    assert other["log"] == []
    assert post(client, "reset").json()["state"] == first


def test_a_post_from_an_unknown_session_does_nothing(client):
    answer = post(client, "approve", id="p1")
    assert answer.status_code == 409 and answer.json()["state"]["log"] == []


def test_bad_requests(client):
    client.get("/api/state")
    assert client.post("/api/approve", content="id=p1").status_code == 422
    assert post(client, "definition", months="6").status_code == 422
    assert post(client, "definition", months=7).status_code == 409
    assert post(client, "refuse", id="p1", reason="x" * 5000).status_code == 422
