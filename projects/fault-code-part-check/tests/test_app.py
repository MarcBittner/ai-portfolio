import json
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from faultpart.api import app

ROOT = Path(__file__).resolve().parents[1]
client = TestClient(app)


def find(n, reader):
    r = client.post("/api/find", json={"n": n, "reader": reader})
    assert r.status_code == 200, r.text
    return r.json()


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Which part goes on the truck?" in client.get("/").text


def test_every_prepared_fault_runs_on_its_recording_for_every_choice():
    for n in (1, 2, 3, 4, 6, 7, 8, 15):
        for reader in ("small", "large", "cascade"):
            assert find(n, reader)["headline"].startswith("Take ")


def test_the_first_fault_names_the_cable_set_and_the_silent_system():
    r = find(1, "large")
    assert r["part"] == "K-4471"
    assert "did not answer" in r["line"]
    assert [f["id"] for f in r["facts"]] == ["meaning", "why", "stock", "history"]


def test_input_is_limited():
    for body in ({"n": 61, "reader": "small"}, {"n": 1, "reader": "other"}):
        assert client.post("/api/find", json=body).status_code == 422


def test_the_counts_shown_are_the_counts_of_a_run(monkeypatch):
    sys.path.insert(0, str(ROOT / "tools"))
    import evaluate

    monkeypatch.setenv("ASK_TIMEOUT", "0.5")
    committed = json.loads((ROOT / "src/faultpart/data/evaluation.json").read_text())
    assert evaluate.evaluate() == committed


def test_starts_and_answers_with_no_network():
    code = (
        "import socket\n"
        "def no(*a, **k): raise OSError('no network in this test')\n"
        "socket.socket.connect = no; socket.getaddrinfo = no; socket.create_connection = no\n"
        "from faultpart import graph\n"
        "print(graph.run(1, 'cascade')['part'])\n"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60,
                         env={"PYTHONPATH": str(ROOT / "src"), "LANGSMITH_TRACING": "false"})
    assert out.stdout.strip() == "K-4471", out.stderr
