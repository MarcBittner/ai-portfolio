from fastapi.testclient import TestClient

from recordx.api import app

client = TestClient(app)


def test_rest():
    assert client.get("/health").json() == {"status": "ok"}
    assert len(client.get("/api/pods").json()) == 3
    assert client.get("/api/pods/release/run", params={"shared": True}).json()["totals"]["safe"]
    assert client.get("/api/pods/nope/run").status_code == 404
    assert client.get("/api/changes/purpose/impact").json()["fix_first"] == ["Payer exchange"]
    assert client.get("/api/changes/nope/impact").status_code == 404


def test_graphql():
    body = client.post("/graphql", json={"query": "{ pods(shared: true) { key totals { safe } } }"}).json()
    assert all(p["totals"]["safe"] for p in body["data"]["pods"])
