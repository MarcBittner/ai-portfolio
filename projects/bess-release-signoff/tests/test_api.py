import pytest
from fastapi.testclient import TestClient

from signoff.api import app
from signoff.data import SAMPLE_NEEDS


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(app)


def test_pages_and_assess(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Storage release signoff" in client.get("/").text
    assert client.post("/api/assess", json={"site": "dc"}).json()["trace"]
    assert client.post("/api/assess", json={"site": "nope"}).status_code == 404


def test_signing_needs_a_clean_release(client):
    body = {"site": "dc", "release": "construction", "approve": True, "signer": "A"}
    assert client.post("/api/sign", json=body).status_code == 409
    assert client.post("/api/sign", json={**body, "approve": False}).json()["decision"] == "held"
    assert client.post("/api/sign", json={**body, "site": "peak"}).json()["decision"] == "released"


def test_memo_and_requirement_without_a_model(client):
    out = client.post("/api/memo", json={"site": "dc", "release": "quotation", "use_model": True}).json()
    assert out["source"] == "rules" and out["text"].startswith("NO")
    drafts = [client.post("/api/requirement", json={"need": n}).json() for n in SAMPLE_NEEDS]
    assert [d["accepted"] for d in drafts] == [True, True, False]
