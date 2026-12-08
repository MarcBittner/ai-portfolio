"""Opt-in smoke tests against a RUNNING struct-ft service (local or deployed).

    ./run.sh smoke                                   # local server, auto start/stop
    ./run.sh smoke --url https://deploy.example.com  # remote deployment
"""
import os
import time

import httpx
import pytest

BASE_URL = os.environ.get("STRUCT_FT_BASE_URL", "http://127.0.0.1:8042").rstrip("/")
TIMEOUT = httpx.Timeout(60.0, connect=20.0)

pytestmark = pytest.mark.skipif(
    os.environ.get("STRUCT_FT_LIVE") != "1",
    reason="live deploy tests; set STRUCT_FT_LIVE=1 (or use ./run.sh smoke) to run",
)


@pytest.fixture(scope="module")
def c():
    with httpx.Client(base_url=BASE_URL, timeout=TIMEOUT) as client:
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            try:
                if client.get("/health").status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(2)
        else:
            pytest.skip(f"service at {BASE_URL} not ready")
        yield client


def test_health_and_ui(c):
    assert c.get("/health").json()["status"] == "ok"
    assert "struct-ft" in c.get("/").text


def test_examples_extract_and_repair(c):
    exs = c.get("/examples").json()["examples"]
    assert len(exs) >= 3
    body = c.post("/extract", json={"kind": exs[-1]["kind"], "text": exs[-1]["text"],
                                    "provider": "offline"}).json()
    assert body["valid"] and body["repair_rounds"] >= 1


def test_eval_recorded(c):
    body = c.get("/eval").json()
    assert body["results"]["lora"]["measured"] is False
    assert body["dataset"]["leakage"]["clean"] is True
