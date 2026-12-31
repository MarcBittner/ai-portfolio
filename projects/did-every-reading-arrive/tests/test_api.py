import os

import pytest
from fastapi.testclient import TestClient

from arrive.app import create_app


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app(os.environ["DATABASE_URL"])) as c:
        yield c


def play(client, minutes, once=True, memory="large"):
    cut = client.post("/api/runs", json={"minutes": minutes, "once": once, "memory": memory})
    assert cut.status_code == 200, cut.text
    back = client.post(f"/api/runs/{cut.json()['run']}/restore")
    assert back.status_code == 200, back.text
    return cut.json(), back.json()


def seven(frame):
    return next(t for t in frame["trucks"] if t["truck"] == 7)


@pytest.mark.parametrize("minutes", [5, 20, 60])
def test_a_break_ends_complete_over_the_real_socket(client, minutes):
    cut, back = play(client, minutes)
    end_of_break = seven(cut["frames"][-1])
    assert end_of_break["missing"] == minutes * 6
    assert end_of_break["age_s"] == minutes * 60
    assert back["result"]["complete"] is True
    assert len(back["frames"][-1]["trucks"]) == 8
    assert all(t["missing"] == 0 and t["twice"] == 0 and t["made"] == t["stored"] for t in back["frames"][-1]["trucks"])
    assert seven(back["frames"][0])["age_s"] == 0


def test_switches_show_doubles_and_loss_with_times(client):
    _, back = play(client, 20, once=False, memory="small")
    result = back["result"]
    assert result["complete"] is False
    assert result["twice"] > 0
    assert result["gaps"][0]["from"] == 61
    assert result["gaps"][0]["from_time"] == "06:10:00"


def test_five_minutes_fits_in_the_small_memory(client):
    _, back = play(client, 5, memory="small")
    assert back["result"]["complete"] is True


def test_two_visitors_have_separate_runs(client):
    a = client.post("/api/runs", json={"minutes": 5, "once": True, "memory": "large"}).json()
    b = client.post("/api/runs", json={"minutes": 60, "once": True, "memory": "large"}).json()
    assert client.post(f"/api/runs/{a['run']}/restore").json()["result"]["made"] < \
        client.post(f"/api/runs/{b['run']}/restore").json()["result"]["made"]


def test_reset_and_wrong_requests(client):
    run = client.post("/api/runs", json={"minutes": 5, "once": True, "memory": "large"}).json()["run"]
    assert client.delete(f"/api/runs/{run}").status_code == 204
    assert client.post(f"/api/runs/{run}/restore").status_code == 404
    again = client.post("/api/runs", json={"minutes": 5, "once": True, "memory": "large"}).json()["run"]
    client.post(f"/api/runs/{again}/restore")
    assert client.post(f"/api/runs/{again}/restore").status_code == 409
    assert client.post("/api/runs", json={"minutes": 7, "once": True, "memory": "large"}).status_code == 422
    assert client.get("/health").status_code == 200
    assert "Truck 7" in client.get("/").text


def test_a_restarted_truck_program_gives_a_plain_answer(client):
    run = client.post("/api/runs", json={"minutes": 5, "once": True, "memory": "large"}).json()["run"]
    client.app.state.fleet.kill()
    r = client.post(f"/api/runs/{run}/restore")
    assert r.status_code == 404
    assert "again" in r.json()["detail"]
    play(client, 5)
