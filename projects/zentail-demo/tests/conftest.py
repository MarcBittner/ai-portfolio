from __future__ import annotations

import os
import socket
import subprocess
import time
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session", autouse=True)
def stack(tmp_path_factory):
    if not os.environ.get("DATABASE_URL"):
        pytest.fail("DATABASE_URL is not set: the tests need PostgreSQL (see ci-services)")
    binary = tmp_path_factory.mktemp("adapterd") / "adapterd"
    build = subprocess.run(
        ["go", "build", "-o", str(binary), "./cmd/adapterd"],
        cwd=ROOT / "adapters", capture_output=True, text=True,
    )
    if build.returncode != 0:
        pytest.fail(f"go build failed:\n{build.stderr}")
    port = _free_port()
    env = {**os.environ, "ADAPTER_ADDR": f"127.0.0.1:{port}", "ADAPTER_RATE_SCALE": "500"}
    proc = subprocess.Popen([str(binary)], env=env)
    base = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            if httpx.get(base + "/health", timeout=0.5).status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.05)
    else:
        proc.kill()
        pytest.fail("adapterd did not start")
    os.environ["ADAPTERS_URL"] = base
    os.environ["CHANNELHUB_WORKER"] = "0"
    from channelhub import adapters, db

    adapters.reset()
    db.init_schema()
    db.wipe_all()
    yield base
    proc.terminate()
    proc.wait(timeout=5)
    db.close()


@pytest.fixture
def client(stack):
    from fastapi.testclient import TestClient

    from channelhub.api import app

    return TestClient(app)


def product(client, sku: str) -> dict:
    return next(p for p in client.get("/api/products").json()["products"] if p["sku"] == sku)


def listing(client, sku: str, channel: str) -> dict:
    return product(client, sku)["listings"][channel]
