import pytest
from fastapi.testclient import TestClient

from releaseaudit import runner
from releaseaudit.api import app


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = TestClient(app)
    c.post("/api/reset")
    return c


def test_guided_path(client):
    assert client.get("/health").status_code == 200
    refused = client.post("/api/publish")
    assert refused.status_code == 409 and len(refused.json()["blockers"]) == 4
    assert client.post("/api/tasks/duration/change", json={"change": "drop:test_rejects_garbage"}).status_code == 409
    for task, change in [("duration", "loosen:test_rejects_garbage"), ("tags", "loosen:test_each_tag_once"),
                         ("csv", "add:test_doubled_quotes"), ("versions", "seal")]:
        assert client.post(f"/api/tasks/{task}/change", json={"change": change}).status_code == 200
    assert client.post("/api/publish").status_code == 200
    assert client.get("/api/release.json").json()["tie"] is True
    assert client.post("/api/reset").json()["released"] is None


def test_errors(client):
    assert client.get("/api/tasks/nope").status_code == 404
    assert client.post("/api/tasks/pages/change", json={"change": "loosen:nope"}).status_code == 422
    assert client.get("/api/release.json").status_code == 409


def test_reader_endpoint_names_its_source(client):
    out = client.post("/api/tasks/duration/read", json={"test": "test_rejects_garbage"}).json()
    assert out["source"] == "rules" and out["verdict"] == "not_stated"


def test_a_patch_that_never_ends_is_a_failure_not_a_hang():
    out = runner.run("def f():\n    while True: pass\n", "def test_f(m):\n    m.f()\n", 0, timeout=0.5)
    assert out == {"test_f": {"ok": False, "message": "stopped after 0.5 s"}}


def test_a_patch_that_does_not_load_fails_every_test():
    out = runner.run("def f(:\n", "def test_f(m):\n    m.f()\n", 0)
    assert not out["test_f"]["ok"] and "SyntaxError" in out["test_f"]["message"]
