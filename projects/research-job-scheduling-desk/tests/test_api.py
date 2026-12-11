from fastapi.testclient import TestClient

from gpuq import llm
from gpuq.api import app

client = TestClient(app)


def post(path, **body):
    return client.post(path, json={"session": "t", **body})


def test_guided_path_without_a_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").status_code == 200
    job = post("/api/intake", text="research needs 16 GPUs for 12 hours").json()
    assert job["decision"] == "accepted" and job["tier"] == "offline" and job["cost"] == 480
    assert set(client.get("/api/queue").json()["policies"]) == {"fifo", "backfill", "fair"}
    tri = post("/api/triage", node="gpu-07", log="Xid 79 GPU has fallen off the bus").json()
    assert tri["proposal"]["approvable"]
    assert post("/api/approve", node="gpu-07").json()["nodes"]["gpu-07"] == "repair"
    assert post("/api/move", node="gpu-07", to="in_service").status_code == 409
    assert post("/api/update").json()["label"]


def test_update_with_invented_number_is_rejected(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a: ("Ship backfill scheduler to save $999999.", "fallback", "small model"))
    assert "rejected" in post("/api/update").json()["label"]
