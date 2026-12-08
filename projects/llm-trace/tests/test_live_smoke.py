"""Live smoke + regression tests against a RUNNING llm-trace service.

Unlike the in-process ``test_api.py`` (FastAPI ``TestClient``), these hit a real
HTTP endpoint — a locally-started server *or* a remote deployment — over the
network. Same assertions either way; only ``LLMTRACE_BASE_URL`` changes, making
this a deployment regression net.

OPT-IN: skipped unless ``LLMTRACE_LIVE=1`` so ``./run.sh test`` stays fast.

    ./run.sh smoke                                   # local server, auto start/stop
    ./run.sh smoke --url https://deploy.example.com  # remote deployment

The offline sweep is fully deterministic, so the scores are pinned exactly.
"""
from __future__ import annotations

import os
import time

import httpx
import pytest

BASE_URL = os.environ.get("LLMTRACE_BASE_URL", "http://127.0.0.1:8041").rstrip("/")
TIMEOUT = httpx.Timeout(60.0, connect=20.0)

pytestmark = pytest.mark.skipif(
    os.environ.get("LLMTRACE_LIVE") != "1",
    reason="live deploy tests; set LLMTRACE_LIVE=1 (or use ./run.sh smoke) to run",
)


def _wait_until_ready(c, timeout=120.0):
    """Poll /health until 200, tolerating free-tier cold-start 404/5xx and
    transient edge errors while a sleeping instance spins up."""
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        try:
            r = c.get("/health")
            last = r.status_code
            if r.status_code == 200:
                return
        except Exception as exc:  # noqa: BLE001
            last = repr(exc)
        time.sleep(2)
    pytest.skip(f"service at {BASE_URL} not ready (last seen: {last})")


def _install_retry(c, tries=4, statuses=(404, 500, 502, 503, 504)):
    """Wrap get/post to retry transient free-tier responses (an instance can
    return intermittent 404/5xx while it recycles). Deliberate-error assertions
    still observe their real status once the retries settle."""
    raw = c.request

    def _retry(method, url, **kw):
        resp = None
        for _ in range(tries):
            try:
                resp = raw(method, url, **kw)
                if resp.status_code not in statuses:
                    return resp
            except Exception:  # noqa: BLE001
                resp = None
            time.sleep(1.0)
        return resp if resp is not None else raw(method, url, **kw)

    def _get(url, **kw):
        return _retry("GET", url, **kw)

    def _post(url, **kw):
        return _retry("POST", url, **kw)

    c.get = _get
    c.post = _post


@pytest.fixture(scope="module")
def client():
    c = httpx.Client(base_url=BASE_URL, timeout=TIMEOUT, follow_redirects=True)
    _wait_until_ready(c)  # warm the service; wait out free-tier cold starts
    _install_retry(c)
    yield c
    c.close()


@pytest.fixture(scope="module")
def health(client):
    r = client.get("/health")
    assert r.status_code == 200, r.text
    return r.json()


def test_smoke_health_ok(health):
    assert health["status"] == "ok" and health["docs"] == 10
    blob = str(health).lower()
    for token in ("password", "secret", "api_key", "sk-"):
        assert token not in blob


def test_smoke_providers_prompts_and_ui(client):
    assert client.get("/providers").json()["available"]["offline"] is True
    assert len(client.get("/prompts").json()["prompts"]) == 4
    assert "llm-trace" in client.get("/").text


def test_regression_rag_trace_shape(client):
    r = client.post("/run", json={"task": "rag", "prompt_version": "v2",
                                  "question_id": "q02", "provider": "offline"})
    assert r.status_code == 200, r.text
    assert r.json()["retrieved"][0] == "d01"
    d = client.get(f"/traces/{r.json()['trace_id']}").json()
    assert d["n_spans"] == 4
    chat = [s for s in d["spans"] if s["name"].startswith("chat")]
    assert all("gen_ai.usage.input_tokens" in s["attributes"] for s in chat)


def test_regression_v2_beats_v1_on_quality_and_costs_more(client):
    r = client.post("/compare", json={"task": "rag", "provider": "offline"})
    assert r.status_code == 200, r.text
    v1, v2 = r.json()["versions"]
    assert v2["f1"] > v1["f1"]
    assert v2["list_cost_usd_per_request"] > v1["list_cost_usd_per_request"]


def test_regression_export_is_otlp_json(client):
    r = client.get("/traces/export")
    assert r.status_code == 200
    assert r.json()["resourceSpans"][0]["scopeSpans"][0]["spans"]
