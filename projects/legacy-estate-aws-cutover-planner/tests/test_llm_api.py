import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from estate import api


class GW(BaseHTTPRequestHandler):
    classify, summary, tier = "emr", "Eleven hosts move in 99999 waves.", "fallback"

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))))
        is_cls = "one word" in body["messages"][0]["content"]
        out = json.dumps({"choices": [{"message": {"content": type(self).classify if is_cls else type(self).summary}}],
                          "x_tier": type(self).tier, "x_label": "small CPU model"}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


@pytest.fixture
def gw(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), GW)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    GW.classify, GW.summary, GW.tier = "emr", "Eleven hosts move in 99999 waves.", "fallback"
    yield GW
    srv.shutdown()


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "html" in client.get("/").headers["content-type"]


def test_plan_offline(client):
    p = client.post("/api/plan", json={"sample": "estate"}).json()
    assert p["hosts"] == 12 and p["manual"] == 2 and p["lint"] == []
    assert {x["source"] for x in p["placements"]} <= {"rule", "keywords", "none"}


def test_plan_with_model_labels_tier(gw, monkeypatch):
    p = TestClient(api.app).post("/api/plan", json={"sample": "estate"}).json()
    by = {x["host"]: x for x in p["placements"]}
    assert by["etl-01"]["source"] == "model+keywords" and by["etl-01"]["tier"] == "fallback"
    assert by["scoring-01"]["source"] == "model" and by["scoring-01"]["target"] == "emr"
    GW.classify = "ecs"
    by2 = {x["host"]: x for x in TestClient(api.app).post("/api/plan", json={"sample": "estate"}).json()["placements"]}
    assert by2["scoring-01"]["target"] == "manual-review"
    assert by["db-orders"]["source"] == "rule"


def test_model_junk_does_not_change_target(gw):
    gw.classify = "banana"
    by = {x["host"]: x for x in TestClient(api.app).post("/api/plan", json={"sample": "estate"}).json()["placements"]}
    assert by["etl-01"]["target"] == "emr" and by["etl-01"]["source"] == "keywords"
    assert by["scoring-01"]["target"] == "manual-review"


def test_summary_grounding(gw):
    c = TestClient(api.app)
    assert c.post("/api/summary", json={"sample": "estate"}).json()["grounded"] is False
    gw.summary = "The 12 hosts move in waves."
    assert c.post("/api/summary", json={"sample": "estate"}).json()["grounded"] is True


def test_summary_offline_tier_uses_template(gw):
    gw.tier = "offline"
    out = TestClient(api.app).post("/api/summary", json={"sample": "small"}).json()
    assert out["tier"] == "offline" and "2 hosts" in out["text"]


def test_errors(client):
    assert client.post("/api/plan", json={"sample": "cycle"}).status_code == 422
    assert client.post("/api/plan", json={"sample": "nope"}).status_code == 404
    assert client.post("/api/plan", json={"estate": {"hosts": []}}).status_code == 422


def test_lint_endpoint(client):
    t = client.get("/api/sample/terraform").json()["text"]
    assert len(client.post("/api/lint", json={"text": t}).json()["findings"]) >= 8


def test_eval_endpoint(client):
    assert client.get("/api/eval").json()["gate"] is True
