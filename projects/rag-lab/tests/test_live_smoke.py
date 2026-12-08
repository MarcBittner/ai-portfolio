"""Live smoke + regression tests against a RUNNING rag-lab service.

Unlike the in-process ``test_api.py`` (FastAPI ``TestClient``), these hit a real
HTTP endpoint — a locally-started server *or* a remote deployment — over the
network. Same assertions either way; only ``RAGBENCH_BASE_URL`` changes, making
this a deployment regression net.

OPT-IN: skipped unless ``RAGBENCH_LIVE=1`` so ``./run.sh test`` stays fast.

    ./run.sh smoke                                   # local server, auto start/stop
    ./run.sh smoke --url https://deploy.example.com  # remote deployment

The offline sweep is fully deterministic, so the scores are pinned exactly.
"""
from __future__ import annotations

import os
import time

import httpx
import pytest

BASE_URL = os.environ.get("RAGBENCH_BASE_URL", "http://127.0.0.1:8016").rstrip("/")
TIMEOUT = httpx.Timeout(60.0, connect=20.0)

pytestmark = pytest.mark.skipif(
    os.environ.get("RAGBENCH_LIVE") != "1",
    reason="live deploy tests; set RAGBENCH_LIVE=1 (or use ./run.sh smoke) to run",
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
    assert health["status"] == "ok" and health["docs"] == 60
    blob = str(health).lower()
    for token in ("password", "secret", "api_key", "sk-"):
        assert token not in blob


def test_smoke_providers_and_ui(client):
    p = client.get("/providers")
    assert p.status_code == 200 and p.json()["max_sweep"] == 24
    assert "rag-lab" in client.get("/").text


def test_regression_bm25_run_is_pinned(client):
    r = client.post("/run", json={"config": {
        "chunker": "recursive", "chunk_size": 32, "overlap": 0, "embedder": "hash",
        "retrieval": "bm25", "reranker": "none", "k": 3}, "detail": False})
    assert r.status_code == 200, r.text
    m = r.json()["metrics"]
    assert m["mrr"] == 0.9651
    assert m["hit_at_1"] == 0.9524


def test_regression_default_sweep_ranks_bm25_first(client):
    g = client.get("/default-grid").json()
    r = client.post("/sweep", json=g)
    assert r.status_code == 200, r.text
    board = r.json()["leaderboard"]
    assert len(board) == 24
    assert board[0]["config"]["retrieval"] == "bm25"
    assert board[-1]["config"]["retrieval"] == "dense"


def test_regression_oversized_sweep_rejected(client):
    r = client.post("/sweep", json={"chunkers": ["fixed", "sentence", "recursive"],
                                    "sizes": [16, 32],
                                    "retrievals": ["dense", "bm25", "hybrid"],
                                    "rerankers": ["none", "lexical"]})
    assert r.status_code == 422
