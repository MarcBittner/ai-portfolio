import json

from gw import make_gateway
from underwriter import engine, samples

TEXT = {c["id"]: c["text"] for c in samples.CASES}


def test_pages(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "underwriter" in client.get("/").text
    assert client.get("/api/eval").json()["gate"]


def test_approve_only_an_offer_and_recompute(client):
    ok = client.post("/api/approve", json={"text": TEXT["healthy"], "reviewer": "R", "advance": 999999})
    assert ok.status_code == 200 and ok.json()["advance"] == 20000 and ok.json()["simulated"]
    assert client.post("/api/approve", json={"text": TEXT["stacked"], "reviewer": "R"}).status_code == 409


def test_bad_statement_is_422(client):
    assert client.post("/api/underwrite", json={"text": "nope"}).status_code == 422


def test_no_model_uses_built_in_answer(client):
    d = client.post("/api/suggest", json={"text": TEXT["unclear"]}).json()
    assert d["source"].startswith("Built-in") and {s["label"] for s in d["suggestions"]} == {"unknown"}


def test_model_suggestion_is_labelled_and_changes_nothing(client, monkeypatch):
    lines = [r["n"] for r in engine.unrecognised(engine.parse(TEXT["unclear"]))]
    srv = make_gateway(json.dumps([{"line": n, "label": "sales", "reason": "x"} for n in lines]))
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    d = client.post("/api/suggest", json={"text": TEXT["unclear"]}).json()
    srv.shutdown()
    assert d["source"].startswith("Suggested by")
    assert client.post("/api/underwrite", json={"text": TEXT["unclear"]}).json()["decision"] == "REFER"


def test_planted_line_is_not_sent_to_the_model(client, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    d = client.post("/api/suggest", json={"text": TEXT["planted"]}).json()
    assert d["source"] == "Held back from the model."
