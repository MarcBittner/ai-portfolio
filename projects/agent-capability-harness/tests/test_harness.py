import asyncio
import io
import urllib.error
import urllib.request

import pytest
from fastapi.testclient import TestClient

from capability_harness import diagnose, gateway
from capability_harness.api import app
from capability_harness.capabilities import CAPABILITIES
from capability_harness.evals import ablation
from capability_harness.runner import run_task
from capability_harness.world import TASKS

ALL = list(CAPABILITIES)


def run(task, caps, **kw):
    return asyncio.run(run_task(task, caps, **kw))


@pytest.mark.parametrize("task", list(TASKS))
def test_bare_fails_and_full_harness_passes(task):
    assert not run(task, [])["passed"]
    full = run(task, ALL)
    assert full["passed"], full["verdict"]
    assert any(e["kind"] == TASKS[task].capability for e in full["events"])


def test_ablation_gate():
    report = asyncio.run(ablation())
    assert report["gate"] == "pass", report["gate_failures"]


def test_compaction_keeps_the_pinned_rule():
    result = run("long-migration", ALL)
    assert max(s["context_chars"] for s in result["steps"]) <= 6000
    assert result["passed"]


def test_spans_are_recorded():
    assert any("run_check" in s["name"] for s in run("stuck-loop", ALL)["spans"])


def test_live_loop_with_a_fake_model(monkeypatch):
    replies = iter(['{"tool": "write_file", "args": {"path": "service.toml", "content": "timeout = 30\\n"}}',
                    'sure: {"tool": "run_check", "args": {"name": "tests"}}', '{"final": "done"}'])
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: (next(replies), "free", "test model"))
    result = run("flaky-tool", ALL, live=True)
    assert result["passed"], result["verdict"]
    assert result["model"] == "test model"


def test_unparseable_live_reply_is_reported(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("I think we should", "offline", "offline text"))
    result = run("flaky-tool", ALL, live=True)
    assert not result["passed"] and "not a tool call" in result["verdict"]


def test_diagnosis_without_a_real_step_is_rejected(monkeypatch):
    done = run("stuck-loop", [])
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("It failed at [step 99].", "free", "m"))
    assert not diagnose.diagnose(done)["accepted"]
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("It repeated the call from [step 2].", "free", "m"))
    assert diagnose.diagnose(done)["accepted"]


def test_api():
    client = TestClient(app)
    assert client.get("/health").json()["status"] == "ok"
    body = client.post("/api/run", json={"task": "planted-order", "capabilities": ["sandbox"]}).json()
    assert body["passed"]
    assert client.post("/api/run", json={"task": "nope"}).status_code == 422
    assert client.get("/api/eval").json()["gate"] == "pass"


def test_busy_gateway_is_retried(monkeypatch):
    calls = []

    class Reply(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def fake(request, timeout):
        calls.append(1)
        if len(calls) == 1:
            body = io.BytesIO(b'{"error": {"retryable": true, "retry_after": 0, "message": "busy"}}')
            raise urllib.error.HTTPError(request.full_url, 429, "busy", {}, body)
        return Reply(b'{"choices": [{"message": {"content": "ok"}}], "x_tier": "free"}')

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(urllib.request, "urlopen", fake)
    assert gateway.chat("s", "p")[0] == "ok" and len(calls) == 2
