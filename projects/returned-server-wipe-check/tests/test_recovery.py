"""A broken-off run goes on at the step it reached; visitors and restarts stay apart."""

from conftest import clean
from fastapi.testclient import TestClient

from wipecheck.app import create_app


def test_a_broken_off_run_goes_on_at_the_step_it_reached(client, app):
    client.post("/api/run", json={"server": "s1", "read_back": True})
    client.post("/api/run/step")
    before = client.post("/api/run/step").json()["run"]
    assert [s["status"] for s in before["steps"]][:3] == ["done", "done", "waiting"]

    again = create_app(app.state.root, keep=True)
    other = TestClient(again, cookies=client.cookies)
    saved = other.get("/api/state").json()["run"]
    assert saved == before
    after = other.post("/api/run/step").json()["run"]
    assert after["steps"][:2] == before["steps"][:2]
    assert after["steps"][2]["status"] == "done"


def test_start_empties_the_work_folder(tmp_path):
    root = tmp_path / "work"
    (root / "old-visitor").mkdir(parents=True)
    create_app(root)
    assert list(root.iterdir()) == []


def test_two_visitors_do_not_see_each_other(app):
    first, second = TestClient(app), TestClient(app)
    clean(first, "s2")
    first.post("/api/replace", json={"server": "s2"})
    state = second.get("/api/state").json()
    assert state["run"] is None
    assert not any(s["replaced"] for s in state["servers"])


def test_reset_brings_back_the_first_visit(client):
    first = client.get("/api/state").json()
    clean(client, "s2")
    client.post("/api/replace", json={"server": "s2"})
    assert client.post("/api/reset").json() == first


def test_wrong_requests_get_a_reason(client):
    assert client.post("/api/run/step").status_code == 409
    assert client.post("/api/run", json={"server": "s9", "read_back": True}).status_code == 422
    assert client.post("/api/run", json={"server": "x" * 500, "read_back": True}).status_code == 422
    clean(client, "s1")
    assert client.post("/api/run/step").status_code == 409


def test_old_visitors_are_cleared_so_the_folder_stays_small(app, monkeypatch):
    monkeypatch.setattr("wipecheck.app.MAX_VISITORS", 3)
    for _ in range(6):
        TestClient(app).post("/api/run", json={"server": "s1", "read_back": True})
    assert len(list(app.state.root.iterdir())) == 3


def test_health_and_page(client):
    assert client.get("/health").status_code == 200
    assert "Clean this server" in client.get("/").text
    assert list(client.app.state.root.iterdir()) == []
