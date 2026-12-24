import os
import time

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="needs PostgreSQL")


@pytest.fixture(scope="module")
def client():
    from stimconsole.api import app
    with TestClient(app) as c:
        yield c


def new(client):
    ws = client.post("/api/workspace").json()["id"]
    return ws, {"X-Workspace": ws}


def patient(client, headers, code):
    return next(p for p in client.get("/api/patients", headers=headers).json() if p["code"] == code)


def stop_early(client, ws, code, score):
    with client.websocket_connect(f"/ws/session?ws={ws}&patient={code}") as socket:
        socket.send_json({"command": "start", "phq9": score})
        deadline = time.monotonic() + 10
        while socket.receive_json()["pulses"] < 5:
            assert time.monotonic() < deadline
        socket.send_json({"command": "stop"})
        while not socket.receive_json()["saved"]:
            assert time.monotonic() < deadline


def test_offline_session_is_sealed_then_stored_once(client):
    ws, headers = new(client)
    before = patient(client, headers, "P-1042")["done"]
    client.post("/api/sync/online", headers=headers, json={"online": False})
    stop_early(client, ws, "P-1042", 9)
    view = client.get("/api/sync", headers=headers).json()
    assert [r["sent"] for r in view["records"]] == [False]
    assert patient(client, headers, "P-1042")["done"] == before

    view = client.post("/api/sync/online", headers=headers, json={"online": True}).json()
    record = view["records"][0]["id"]
    after = patient(client, headers, "P-1042")
    assert after["done"] == before + 1 and after["latest"] == 9
    assert after["sessions"][-1]["outcome"] == "stopped early"

    assert client.post(f"/api/sync/{record}/resend", headers=headers).json()["result"] == "duplicate"
    assert client.post(f"/api/sync/{record}/tamper", headers=headers).json()["result"] == "rejected"
    assert patient(client, headers, "P-1042")["done"] == before + 1


def test_workspaces_are_separate(client):
    ws_a, a = new(client)
    _, b = new(client)
    stop_early(client, ws_a, "P-1161", 18)
    assert patient(client, a, "P-1161")["done"] == 1
    assert patient(client, b, "P-1161")["done"] == 0
    assert client.get("/api/patients").status_code == 404
    assert client.get("/api/patients", headers=a).headers["cache-control"] == "private, no-store"


def test_seeded_status(client):
    _, headers = new(client)
    assert patient(client, headers, "P-1150")["status"] == "remission"
    assert patient(client, headers, "P-1077")["status"] == "response"
    assert patient(client, headers, "P-1128")["status"] == "no response yet"


def test_dropped_link_stops_and_records(client):
    ws, headers = new(client)
    with client.websocket_connect(f"/ws/session?ws={ws}&patient=P-1103") as socket:
        socket.send_json({"command": "start"})
        while socket.receive_json()["pulses"] < 5:
            pass
    deadline = time.monotonic() + 10
    while patient(client, headers, "P-1103")["done"] != 9:
        assert time.monotonic() < deadline
        time.sleep(0.1)
    assert patient(client, headers, "P-1103")["sessions"][-1]["outcome"] == "stopped early"
