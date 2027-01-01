from fastapi.testclient import TestClient

from helperpick.app import app

client = TestClient(app)


def test_health_page_and_one_run():
    assert client.get("/health").json() == {"ok": True}
    assert "Answer it three ways" in client.get("/").text
    assert len(client.get("/api/start").json()["menu"]) == 8
    out = client.get("/api/run", params={"q": "B1", "who": "contracts"}).json()
    assert len(out["answers"]) == 3


def test_unknown_input_is_refused():
    assert client.get("/api/run", params={"q": "ZZ", "who": "both"}).status_code == 422
    assert client.get("/api/run", params={"q": "B1", "who": "nobody"}).status_code == 422
