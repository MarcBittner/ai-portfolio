"""The lab as it really runs: `python -m sharedfate` in a process of its own, on the database in DATABASE_URL."""

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import psycopg
import pytest

from sharedfate.lab.database import plain_url
from sharedfate.lab.memory import children, proportional_mb

ROOT = Path(__file__).parents[1]


class Running:
    def __init__(self, process: subprocess.Popen, port: int, url: str):
        self.process, self.url = process, url
        self.http = httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=20)
        self.most_memory = 0.0

    def state(self) -> dict:
        return self.http.get("/api/state").json()

    def post(self, path: str, **body) -> httpx.Response:
        return self.http.post(f"/api/{path}", json={"by": "Test", **body})

    def settle(self, within: float) -> dict:
        end = time.monotonic() + within
        looked = 0.0
        while time.monotonic() < end:
            state = self.state()
            if state["status"] == "ready" and not state["task"]:
                return state
            if time.monotonic() - looked > 2:
                looked = time.monotonic()
                self.most_memory = max(self.most_memory, self.memory())
            time.sleep(0.3)
        raise AssertionError(f"still busy after {within} s: {state['task']} {state['error']}")

    def run(self, path: str, within: float = 60, **body) -> dict:
        self.settle(30)
        answer = self.post(path, **body)
        assert answer.status_code == 200, answer.text
        return self.settle(within)

    def processes(self, start: str) -> list[int]:
        """Process ids from the operating system, not from what the lab says about itself."""
        found = []
        for pid in children(self.process.pid):
            try:
                if Path(f"/proc/{pid}/comm").read_text().startswith(start):
                    found.append(pid)
            except OSError:
                pass
        return found

    def connections(self) -> int:
        with psycopg.connect(plain_url(self.url)) as connection:
            return connection.execute(
                "SELECT count(*) FROM pg_stat_activity WHERE application_name LIKE 'clinic-w%'").fetchone()[0]

    def database(self) -> list[int]:
        """The processes of the server behind DATABASE_URL. Other PostgreSQL servers on this machine do not count."""
        with psycopg.connect(plain_url(self.url)) as connection:
            inside = {row[0] for row in connection.execute("SELECT pid FROM pg_stat_activity")}
            servers: dict[int, dict[int, int]] = {}
            for comm in Path("/proc").glob("[0-9]*/comm"):
                if _name(comm) != "postgres":
                    continue
                try:
                    status = dict(line.split(":", 1) for line in (comm.parent / "status").read_text().splitlines())
                except OSError:
                    continue
                # In a container a process has a second number, the last one here, and the server reports that one.
                servers.setdefault(int(status["PPid"]), {})[int(status["NSpid"].split()[-1])] = int(comm.parent.name)
        return next(([parent, *own.values()] for parent, own in servers.items() if inside <= own.keys()), [])

    def memory(self) -> float:
        own = proportional_mb(self.database())
        # A database on another machine cannot be read from here. In the image it takes less than this.
        return proportional_mb(children(self.process.pid)) + (own or 80)


def _name(path: Path) -> str:
    try:
        return path.read_text().strip()
    except OSError:
        return ""


@pytest.fixture(scope="session")
def lab():
    url = os.environ.get("DATABASE_URL")
    assert url, "set DATABASE_URL to an empty PostgreSQL database"
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    process = subprocess.Popen([sys.executable, "-m", "sharedfate"], cwd=ROOT,
                               env={**os.environ, "PORT": str(port), "PYTHONPATH": str(ROOT / "src")})
    running = Running(process, port, url)
    try:
        for _ in range(100):
            try:
                running.http.get("/health")
                break
            except httpx.TransportError:
                time.sleep(0.2)
        running.settle(60)
        yield running
    finally:
        process.terminate()
        process.wait(15)
