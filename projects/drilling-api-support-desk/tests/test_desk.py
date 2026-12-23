import shutil
import socket
import subprocess
import sys
import threading
import time

import pytest
import uvicorn
from fastapi.testclient import TestClient

from apidesk import diagnose, mockapi, samples
from apidesk.app import app
from apidesk.tickets import TICKETS

client = TestClient(app)


@pytest.mark.parametrize("ticket", TICKETS, ids=lambda t: t["id"])
def test_every_ticket_is_diagnosed_and_its_fix_proven(ticket):
    answer = diagnose.fix(ticket["url"], ticket["auth"], ticket["goal"])
    assert answer["findings"]
    assert answer["proof"]["ok"], answer["proof"]


def test_tickets_really_are_broken():
    by_id = {t["id"]: mockapi.call(t["url"], t["auth"]) for t in TICKETS}
    assert by_id["T-201"][1]["count"] == 0
    assert [by_id[i][0] for i in ("T-202", "T-204", "T-206")] == [401, 422, 400]
    assert by_id["T-203"][1]["records"][0]["timestamp"] == mockapi.T0
    assert by_id["T-205"][1]["count"] < by_id["T-205"][1]["total_matching"]


def test_an_unknown_well_is_reported_not_invented():
    answer = diagnose.fix("/api/v1/data/wits?limit=5", "API-Key demo-key")
    assert not answer["proof"]["ok"]
    assert answer["findings"][0]["code"] == "well"


@pytest.mark.parametrize("url", ["", "nonsense", "/api/v1/data/wits?well_id=W-1001&limit=abc&skip=-1&start_time=x"])
def test_bad_input_never_crashes(url):
    assert client.post("/api/desk/fix", json={"url": url or "/", "auth": ""}).status_code == 200


def test_api_over_http():
    path = "/api/v1/data/wits?well_id=W-1001&limit=2"
    assert client.get(path).status_code == 401
    reply = client.get(path, headers={"Authorization": "API-Key demo-key"})
    assert reply.json()["count"] == 2
    assert client.get("/").status_code == 200


@pytest.fixture(scope="module")
def live():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join()


@pytest.mark.parametrize("ticket", TICKETS, ids=lambda t: t["id"])
@pytest.mark.parametrize("language", ["python", "javascript"])
def test_the_code_we_send_runs(live, monkeypatch, tmp_path, ticket, language):
    monkeypatch.setenv("PUBLIC_URL", live)
    answer = diagnose.fix(ticket["url"], ticket["auth"], ticket["goal"])
    code = getattr(samples, language)(answer["fixed_url"], answer["paginate"])
    if language == "javascript" and not shutil.which("node"):
        pytest.skip("node is not installed")
    script = tmp_path / ("example.py" if language == "python" else "example.js")
    script.write_text(code)
    command = [sys.executable if language == "python" else "node", str(script)]
    result = subprocess.run(command, check=False, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert f"rows: {answer['proof']['rows']}\n" in result.stdout
