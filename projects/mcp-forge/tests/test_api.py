import pytest
from fastapi.testclient import TestClient

from mcp_forge.api import app, create_app
from mcp_forge.examples import EXAMPLES

client = TestClient(app)


def test_health():
    body = client.get("/health").json()
    assert body["status"] == "ok" and body["provider"] == "offline"


def test_providers_shape():
    body = client.get("/providers").json()
    assert body["active"] == "offline" and body["available"]["offline"] is True
    assert set(body["models"]) == {"ollama", "anthropic", "openrouter", "offline"}


def test_tools_lists_live_server_tools():
    body = client.get("/tools").json()
    assert body["count"] == 4
    assert {t["name"] for t in body["tools"]} == {
        "redact_pii", "scan_prompt", "extract_fields", "score_answer"}
    assert all(t["description"] and t["input_schema"] for t in body["tools"])


def test_examples_cover_three_guided_tasks():
    body = client.get("/examples").json()["examples"]
    assert [e["id"] for e in body] == ["ticket", "invoice", "scan"]


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda e: e["id"])
def test_run_each_example(example):
    r = client.post("/run", json={"task": example["task"]})
    assert r.status_code == 200
    body = r.json()
    assert body["steps"] and body["answer"] and all(s["ok"] for s in body["steps"])


def test_run_over_stdio_transport(monkeypatch):
    monkeypatch.setenv("MCP_FORGE_TRANSPORT", "stdio")
    r = client.post("/run", json={"task": EXAMPLES[2]["task"]})
    assert r.status_code == 200 and r.json()["transport"] == "stdio"


def test_run_rejects_bad_requests():
    assert client.post("/run", json={"task": ""}).status_code == 422
    assert client.post("/run", json={}).status_code == 422
    assert client.post("/run", json={"task": "x" * 8001}).status_code == 422
    assert client.post("/run", content="not json",
                       headers={"content-type": "application/json"}).status_code == 422


def test_index_and_ui_sections():
    html = client.get("/").text
    for needle in ("Engine Diagnostics", "About", "Connect your client", "/mcp", "Theme"):
        assert needle in html


def test_mcp_path_is_mounted():
    headers = {"accept": "application/json, text/event-stream"}
    with TestClient(create_app()) as fresh:
        assert fresh.post("/mcp", json={}, headers=headers).status_code != 404


def test_route_badge_follows_the_last_run():
    assert '"route: " + run.provider' in client.get("/").text
