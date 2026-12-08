import pytest
from fastapi.testclient import TestClient

from street_condition_map import api, llm

client = TestClient(api.app)


def test_health_and_meta():
    assert client.get("/health").json()["status"] == "ok"
    m = client.get("/api/meta").json()
    assert m["total"] > 500 and len(m["guided"]) == 4 and "school" in m["landmarks"]


def test_ask_guided_question():
    r = client.post("/api/ask", json={"question": "Show new illegal dumping within 600 m of the school"}).json()
    assert not r["refused"] and r["spec"]["landmark"] == "school" and "ST_DWithin" in r["sql"]
    assert r["narration"]["source"] == "code" and str(r["facts"]["total"]) in r["answer"]
    assert r["parse"]["parser"] == "rules"
    tile = client.get("/api/tiles/0/0/0", params=r["tile_params"]).json()
    assert sum(h["count"] for h in tile["hexes"]) == r["facts"]["total"]


def test_action_requests_are_refused_without_a_model_call(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("model must not be called")
    monkeypatch.setattr(llm, "chat", boom)
    r = client.post("/api/ask", json={"question": "Email the owners near the park", "model": True}).json()
    assert r["refused"] and "reads the map" in r["reason"]


def test_model_spec_is_validated(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ('{"categories":["pothole"],"status":"open"}', "primary", "m"))
    r = client.post("/api/ask", json={"question": "street damage", "model": True}).json()
    assert r["parse"]["parser"] == "model" and r["spec"]["categories"] == ["pothole"]


@pytest.mark.parametrize("reply", ['{"categories":["lava"]}', '{"drop":1}', "no json", '{"refuse":true}'])
def test_bad_model_spec_falls_back_to_rules(monkeypatch, reply):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (reply, "fallback", "small"))
    r = client.post("/api/ask", json={"question": "graffiti in Riverside", "model": True}).json()
    assert r["parse"]["parser"] == "rules" and "rejected" in r["parse"]["note"]
    assert r["spec"]["district"] == "Riverside"


def test_model_narration_with_invented_number_is_rejected(monkeypatch):
    def fake(system, prompt, *a, **k):
        if system.startswith("You summarise"):
            return "There are 424242 of them.", "fallback", "small"
        return '{"categories":["graffiti"]}', "fallback", "small"
    monkeypatch.setattr(llm, "chat", fake)
    r = client.post("/api/ask", json={"question": "graffiti", "model": True}).json()
    assert r["narration"]["source"] == "code" and r["narration"]["rejected"]


def test_gateway_down_is_reported(monkeypatch):
    def down(*a, **k):
        raise llm.GatewayUnavailable("no gateway configured")
    monkeypatch.setattr(llm, "chat", down)
    r = client.post("/api/ask", json={"question": "graffiti in Riverside", "model": True}).json()
    assert "unavailable" in r["parse"]["note"] and r["narration"]["source"] == "code"


def test_tile_and_detection_errors():
    assert client.get("/api/tiles/9/0/0").status_code == 404
    assert client.get("/api/tiles/0/0/0", params={"status": "bogus"}).status_code == 422
    assert client.get("/api/detection/999999").status_code == 404
    assert client.get("/api/detection/1").json()["passes_seen"]


def test_eval_endpoint_and_index():
    assert client.get("/api/eval").json()["passed"]
    assert "Street condition map" in client.get("/").text
