from __future__ import annotations

import os
import time

import pytest

os.environ.setdefault("SHOPLINE_REAPER", "0")
os.environ["SIM_TICK_DELAY"] = "0.01"


@pytest.fixture(scope="session")
def client():
    if not os.environ.get("DATABASE_URL"):
        pytest.fail("DATABASE_URL is not set: the tests need PostgreSQL (see ci-services)")
    from fastapi.testclient import TestClient

    from shopline.api import app

    with TestClient(app) as c:
        yield c


@pytest.fixture
def fresh(client):
    client.cookies.clear()
    client.get("/api/state")
    client.post("/api/reset")
    return client


def run_line(c, seconds=60):
    assert c.post("/api/sim/run", json={"seconds": seconds}).status_code == 200
    return wait_idle(c)


def wait_idle(c):
    for _ in range(400):
        st = c.get("/api/line").json()
        if not st["running"]:
            return st
        time.sleep(0.05)
    raise AssertionError("run did not finish")
