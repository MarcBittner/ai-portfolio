"""Real PostgreSQL and real Redis. DATABASE_URL (an administrator) and REDIS_URL say where."""

import json
import os
import secrets
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ADMIN_URL = os.environ.get("DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:5432/app")
REDIS_URL = os.environ.get("REDIS_URL", "redis://127.0.0.1:6379/0")

os.environ.setdefault("FAIRTURN_SECRET", secrets.token_urlsafe(32))
os.environ["REDIS_URL"] = REDIS_URL
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "fairturn.settings")
os.environ["FAIRTURN_ADMIN_URL"] = ADMIN_URL


@pytest.fixture(scope="session")
def app_url():
    """Fresh schema and a fresh application role, then Django pointed at that role."""
    from fairturn import db

    url = db.bootstrap(ADMIN_URL)
    os.environ["APP_DATABASE_URL"] = url
    import django

    django.setup()
    return url


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Stack:
    def __init__(self, port):
        self.base = f"http://127.0.0.1:{port}"

    def call(self, method, path, body=None, headers=None):
        request = urllib.request.Request(
            self.base + path,
            method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.status, response.read(), dict(response.headers)
        except urllib.error.HTTPError as error:
            return error.code, error.read(), dict(error.headers)

    def json(self, method, path, body=None, headers=None):
        status, raw, _ = self.call(method, path, body, headers)
        return status, json.loads(raw or b"null")

    def run(self, setting, limit=90):
        """A run during which the machine's clock jumped cannot be timed, so it is run again."""
        for _ in range(8):
            before = time.time() - time.monotonic()
            found = self._run(setting, limit)
            if abs(time.time() - time.monotonic() - before) < 0.5:
                return found
        pytest.skip("the clock of this machine jumped during every try")

    def _run(self, setting, limit):
        status, made = self.json("POST", "/api/runs", {"setting": setting})
        assert status == 202, made
        end = time.time() + limit
        while time.time() < end:
            _, state = self.json("GET", f"/api/runs/{made['run']}")
            if state["status"] in ("done", "failed"):
                assert state["status"] == "done", state
                return made["run"], state["result"]
            time.sleep(0.5)
        raise AssertionError("the run did not finish in time")


@pytest.fixture(scope="session")
def stack():
    """The whole system as the container starts it: web, conductor and Celery workers."""
    port = free_port()
    env = dict(os.environ, PORT=str(port), DATABASE_URL=ADMIN_URL, PYTHONPATH=str(ROOT / "src"))
    env.pop("APP_DATABASE_URL", None)
    log = (ROOT / ".pytest-stack.log").open("w")
    process = subprocess.Popen([sys.executable, "-m", "fairturn.supervisor"], env=env, stdout=log, stderr=log)
    running = Stack(port)
    try:
        for _ in range(240):
            if process.poll() is not None:
                break
            try:
                if running.call("GET", "/health")[0] == 200:
                    break
            except OSError:
                time.sleep(0.25)
        else:
            raise AssertionError("the system did not start")
        assert process.poll() is None, (ROOT / ".pytest-stack.log").read_text()[-4000:]
        yield running
    finally:
        process.terminate()
        process.wait(timeout=30)
        log.close()
