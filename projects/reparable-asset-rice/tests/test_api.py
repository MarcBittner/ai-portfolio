from fastapi.testclient import TestClient

from rar.api import app
from rar.local import LocalStore
from scenario import check, run


def test_scenario_on_local_twin():
    check(run(LocalStore()))


def test_sessions_are_isolated_and_page_serves():
    client = TestClient(app)
    one = client.post("/api/session").json()["session"]
    two = client.post("/api/session").json()["session"]
    assert len(client.post("/api/convert", headers={"x-session": one}).json()["assets"]) == 5
    r = client.post("/api/feed", headers={"x-session": two}, json={"line": "M-1|SN-1001|IN_REPAIR|2026-06-29"}).json()
    assert r["result"] == "UNKNOWN_SERIAL"
    assert "RICE" in client.get("/").text
    assert "PACKAGE BODY rar_rice" in client.get("/api/source/interface").text
