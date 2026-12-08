import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from dataset_builder import dataset, llm_client
from dataset_builder.api import app

client = TestClient(app)


def test_health_and_index():
    assert client.get("/health").json()["status"] == "ok"
    assert "Code evaluation dataset builder" in client.get("/").text


def test_tasks_listing():
    t = client.get("/api/tasks").json()
    assert len(t["tasks"]) == 9 and "model-c" in t["profiles"]


def test_attempt_scripted_and_unknown():
    r = client.post("/api/attempt", json={"task_id": "merge-intervals", "profile": "model-b"}).json()
    assert r["record"]["verdict"]["pattern"] == "edge_case_miss" and r["tier_label"].startswith("scripted")
    assert client.post("/api/attempt", json={"task_id": "nope", "profile": "model-a"}).status_code == 404
    assert client.post("/api/attempt", json={"task_id": "count-pairs", "profile": "x"}).status_code == 422
    over = {"task_id": "count-pairs", "profile": "model-a", "seed": 5000}
    assert client.post("/api/attempt", json=over).status_code == 422


def test_llm_attempt_without_gateway_says_so_and_substitutes_nothing(monkeypatch):
    monkeypatch.setattr(llm_client, "GATEWAY", "")
    r = client.post("/api/attempt", json={"task_id": "merge-intervals", "llm": True}).json()
    assert r["available"] is False and "Nothing was substituted" in r["reason"]


def test_benchmark_export_and_schema():
    b = client.get("/api/benchmark").json()
    assert b["quality"]["overall"]["attempts"] == 27
    text = client.get("/api/export.jsonl?scope=failures").text
    first = json.loads(text.splitlines()[0])
    assert client.post("/api/validate", json=first).json()["valid"]
    first["verdict"]["pattern"] = "bogus"
    assert not client.post("/api/validate", json=first).json()["valid"]
    assert client.get("/api/schema").json()["title"] == dataset.RECORD_SCHEMA["title"]
    assert client.get("/api/export.jsonl?scope=zzz").status_code == 422
    assert client.get("/api/benchmark?seed=100000").status_code == 422


def test_author_endpoints():
    body = {"fn": "clamp", "reference": "def clamp(x, lo, hi):\n    return max(lo, min(x, hi))\n",
            "cases": [{"args": [5, 0, 3], "expected": 3}, {"args": [-1, 0, 3], "expected": 0}]}
    assert client.post("/api/author/check", json=body).json()["ok"]
    g = client.post("/api/author/grade", json={**body, "attempt": "def clamp(x, lo, hi):\n    return lo\n"}).json()
    assert not g["record"]["verdict"]["hardened_pass"]
    assert client.post("/api/author/grade", json=body).status_code == 422
    assert client.post("/api/author/check", json={**body, "fn": "a b"}).status_code == 422
    bad = client.post("/api/author/grade", json={**body, "attempt": "import subprocess\n"}).json()
    assert bad["record"]["verdict"]["pattern"] == "forbidden_construct"


class _Gateway(BaseHTTPRequestHandler):
    reply = "```python\ndef merge_intervals(iv):\n    return sorted(iv)\n```"
    tier = "fallback"

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length", 0)))
        body = json.dumps({"model": "qwen-test", "x_tier": type(self).tier, "x_label": "small CPU model",
                           "choices": [{"message": {"content": type(self).reply}}]}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def gateway(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), _Gateway)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(llm_client, "GATEWAY", f"http://127.0.0.1:{srv.server_port}")
    yield _Gateway
    srv.shutdown()


def test_llm_attempt_is_graded_for_real_and_tier_is_labelled(gateway):
    gateway.tier = "fallback"
    r = client.post("/api/attempt", json={"task_id": "merge-intervals", "llm": True}).json()
    assert r["available"] and r["tier_label"] == "fallback: qwen-test (small CPU model)"
    rec = r["record"]
    assert rec["attempt_source"] == {"kind": "llm", "name": "qwen-test", "tier": "fallback"}
    assert rec["verdict"]["hardened_pass"] is False
    assert rec["rationale"]["source"] == "llm" and dataset.validate(rec) == []


def test_offline_tier_is_not_presented_as_a_model(gateway):
    gateway.tier = "offline"
    assert client.post("/api/attempt", json={"task_id": "merge-intervals", "llm": True}).json()["available"] is False


def test_extract_code_variants():
    assert llm_client.extract_code("x\n```python\na=1\n```\ny") == "a=1\n"
    assert llm_client.extract_code("```\nb=2\n```") == "b=2\n"
    assert llm_client.extract_code("c=3") == "c=3\n"


def test_gateway_prewarm_file_matches_the_attempt_requests():
    import pathlib

    from dataset_builder.tasks import TASKS

    path = pathlib.Path(__file__).parents[2] / "llm-gateway" / "prewarm.jsonl"
    if not path.exists():
        pytest.skip("monorepo prewarm file not present")
    lines = [json.loads(x) for x in path.read_text().splitlines() if x.strip()]
    for t in TASKS:
        want = {"messages": llm_client.attempt_messages(t), "model": None, "max_tokens": llm_client.ATTEMPT_TOKENS}
        assert want in lines, t.id
