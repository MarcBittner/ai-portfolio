"""Live smoke + regression tests against a RUNNING agent-evals service.

Unlike the in-process ``test_api.py`` (FastAPI ``TestClient``), these hit a real
HTTP endpoint — a locally-started server *or* a remote deployment — over the
network. Same assertions either way; only ``AGENT_EVALS_BASE_URL`` changes, making
this a deployment regression net.

OPT-IN: skipped unless ``AGENT_EVALS_LIVE=1`` so ``./run.sh test`` stays fast.

    ./run.sh smoke                                   # local server, auto start/stop
    ./run.sh smoke --url https://deploy.example.com  # remote deployment

Forced offline and seeded, so the scores are pinned exactly.
"""
from __future__ import annotations

import os
import time

import httpx
import pytest

BASE_URL = os.environ.get("AGENT_EVALS_BASE_URL", "http://127.0.0.1:8040").rstrip("/")
TIMEOUT = httpx.Timeout(60.0, connect=20.0)

pytestmark = pytest.mark.skipif(
    os.environ.get("AGENT_EVALS_LIVE") != "1",
    reason="live deploy tests; set AGENT_EVALS_LIVE=1 (or use ./run.sh smoke) to run",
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
    assert health["status"] == "ok" and health["tasks"] == 30 and health["tools"] == 4
    blob = str(health).lower()
    for token in ("password", "secret", "api_key", "sk-"):
        assert token not in blob


def test_smoke_providers_suite_and_ui(client):
    p = client.get("/providers")
    assert p.status_code == 200 and p.json()["limits"]["max_k"] == 10
    s = client.get("/suite").json()
    assert len(s["tasks"]) == 30 and len(s["tools"]) == 4
    assert "agent-evals" in client.get("/").text


def test_regression_rule_planner_is_pinned(client):
    r = client.post("/run", json={"config": {"planner": "rule", "max_steps": 4,
                                             "descriptions": "rich"},
                                  "k": 1, "detail": False})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["metrics"]["success_rate"] == 0.8
    failed = {t["id"] for t in body["per_task"] if t["successes"] == 0}
    assert failed == {"t10", "t23", "t25", "t28", "t29", "t30"}


def test_regression_seeded_llm_standin_is_pinned(client):
    r = client.post("/run", json={"config": {"planner": "llm", "max_steps": 8,
                                             "descriptions": "rich"},
                                  "k": 5, "seed": 7, "use_llm": False,
                                  "detail": False})
    m = r.json()["metrics"]
    assert m["success_rate"] == 0.9733 and m["pass_k"] == 0.9


def test_regression_default_comparison_ranks(client):
    r = client.post("/compare", json={"k": 5, "seed": 7})
    assert r.status_code == 200, r.text
    board = r.json()["leaderboard"]
    assert len(board) == 12
    assert board[0]["key"] == "llm|steps8|rich"
    assert board[-1]["key"] == "llm|steps2|terse"


def test_regression_trajectory_diff_against_gold(client):
    r = client.post("/run", json={"config": {"planner": "rule"}, "k": 1,
                                  "task_ids": ["t20"]})
    traj = r.json()["per_task"][0]["trajectory"]
    assert [s["tool"] for s in traj["steps"]] == ["search", "convert"]
    assert all(d["status"] == "matched" for d in traj["diff"])


def test_regression_bad_input_rejected(client):
    assert client.post("/run", json={"k": 99}).status_code == 422
    assert client.post("/run", json={"task_ids": ["nope"]}).status_code == 422
