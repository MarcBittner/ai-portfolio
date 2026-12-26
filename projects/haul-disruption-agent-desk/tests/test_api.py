import time

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("TMPDIR", str(tmp_path_factory.mktemp("db")))
        patch.delenv("LLM_GATEWAY_URL", raising=False)
        from hauldesk.main import app

        yield TestClient(app)


def visit(client):
    return {"x-visit": client.post("/api/visits").json()["visit"]}


def test_two_visitors_do_not_see_each_other(client):
    one, two = visit(client), visit(client)
    client.post("/api/lines", json={"text": "T02 tagged out."}, headers=one)
    assert len(client.get("/api/visit", headers=one).json()["lines"]) == 6
    assert len(client.get("/api/visit", headers=two).json()["lines"]) == 5
    run = client.post("/api/runs", json={}, headers=one).json()["run"]["id"]
    assert client.post(f"/api/runs/{run}/approve", json={"role": "supervisor"}, headers=two).status_code == 404


def test_refusals_have_a_reason(client):
    me = visit(client)
    assert client.get("/api/visit", headers={"x-visit": "nobody"}).status_code == 404
    assert client.post("/api/lines", json={"text": "  \n "}, headers=me).status_code == 422
    assert client.post("/api/lines", json={"text": "x" * 201}, headers=me).status_code == 422
    assert client.post("/api/lines", content=b"x" * 6000, headers=me).status_code == 413
    assert client.post("/api/runs", json={"fault": "nope"}, headers=me).status_code == 422
    assert client.post("/api/runs/99999/approve", json={"role": "supervisor"}, headers=me).status_code == 404
    client.post("/api/runs", json={"fault": "blast"}, headers=me)
    assert client.post("/api/runs", json={}, headers=me).json()["detail"] == "The agent is still running."
    for n in range(35):
        client.post("/api/lines", json={"text": f"note {n}"}, headers=me)
    assert "full" in client.post("/api/lines", json={"text": "one more"}, headers=me).json()["detail"]


def test_a_dispatcher_is_refused_over_http(client):
    me = visit(client)
    run = client.post("/api/runs", json={}, headers=me).json()["run"]["id"]
    while client.get("/api/visit", headers=me).json()["run"]["status"] == "running":
        time.sleep(0.02)
    client.post(f"/api/runs/{run}/answer", json={"line": 5, "value": "fine"}, headers=me)
    refused = client.post(f"/api/runs/{run}/approve", json={"role": "dispatcher"}, headers=me)
    assert refused.status_code == 403
    assert "DI-01 revision 2" in refused.json()["detail"]


def test_test_set_over_http(client):
    assert client.post("/api/evals", headers=visit(client)).json()["totals"]["wrong"] == 0


def test_odd_input_gets_no_server_error(client):
    me = visit(client)
    assert client.post("/api/lines", content=b'{"text": "\\ud800 T02 down"}', headers=me).status_code == 422
    assert client.post(f"/api/runs/{10**30}/approve", json={"role": "supervisor"}, headers=me).status_code == 422
    assert client.post(f"/api/runs/{10**30}/resume", json={}, headers=me).status_code == 422


def test_an_unknown_address_leads_to_the_page(client):
    gone = client.get("/no/such/page", follow_redirects=False)
    assert (gone.status_code, gone.headers["location"]) == (307, "/")
    assert client.get("/api/nothing").status_code == 404
    assert client.get("/assets/nothing.js").status_code == 404
