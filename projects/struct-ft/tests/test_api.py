from fastapi.testclient import TestClient

from structft.api import app

client = TestClient(app, raise_server_exceptions=False)


def test_health_providers_limits():
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/providers").json()["active"] == "offline"
    assert client.get("/limits").json()["max_repair_rounds"] == 3


def test_ui_has_required_sections():
    html = client.get("/").text
    for needle in ("Engine Diagnostics", "About", "Try this", "theme"):
        assert needle in html


def test_examples_include_a_two_round_repair():
    exs = client.get("/examples").json()["examples"]
    assert {e["kind"] for e in exs} == {"invoice", "ticket", "job"}
    body = client.post("/extract", json={"kind": exs[-1]["kind"], "text": exs[-1]["text"],
                                         "provider": "offline"}).json()
    assert body["valid"] and body["repair_rounds"] >= 2


def test_extract_returns_trace():
    ex = client.get("/examples").json()["examples"][0]
    body = client.post("/extract", json={"kind": ex["kind"], "text": ex["text"]}).json()
    assert {"valid", "repair_rounds", "attempts", "tokens_in", "cost_usd"} <= set(body)


def test_extract_disable_repair():
    exs = client.get("/examples").json()["examples"]
    body = client.post("/extract", json={"kind": exs[-1]["kind"], "text": exs[-1]["text"],
                                         "max_rounds": 0}).json()
    assert not body["valid"] and body["repair_rounds"] == 0


def test_eval_endpoint_matches_recorded_results():
    body = client.get("/eval").json()
    assert len(body["results"]["rows"]) == 2
    assert body["results"]["lora"]["measured"] is False
    assert body["dataset"]["leakage"]["clean"] is True


def test_schemas_endpoint():
    assert set(client.get("/schemas").json()) == {"invoice", "ticket", "job"}
