from fastapi.testclient import TestClient

from railperc.app import app

client = TestClient(app)


def test_frame_and_health():
    assert client.get("/health").json()["ok"]
    body = client.get("/api/frame", params={"condition": "clear", "kind": "vehicle", "distance": 60}).json()
    assert body["decision"]["action"] in ("BRAKE", "EMERGENCY")
    assert body["image"].startswith("data:image/png")


def test_bad_input_is_rejected():
    assert client.get("/api/frame", params={"model": "v9"}).status_code == 422
    assert client.get("/api/frame", params={"distance": 5000}).status_code == 422
    assert client.post("/api/dataset", json={"ids": [-1]}).status_code == 422


def test_approach_and_mining_flow():
    run = client.get("/api/approach", params={"condition": "clear", "kind": "vehicle"}).json()
    assert run["stops_in_time"]
    queue = client.get("/api/queue").json()
    ids = [queue[0]["id"], queue[1]["id"]]
    assert client.get(f"/api/queue/{ids[0]}").status_code == 200
    assert client.post("/api/dataset", json={"ids": ids}).json()["frames"] == 2
