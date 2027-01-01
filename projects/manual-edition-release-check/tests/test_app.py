import time

from fastapi.testclient import TestClient

from editioncheck.app import create_app


def wait(client):
    for _ in range(200):
        if not client.get("/api/progress").json()["running"]:
            return
        time.sleep(0.1)
    raise AssertionError("the build did not finish")


def test_page_build_progress_ask_and_the_refused_presses(seeded):
    with TestClient(create_app(seeded)) as client:
        assert client.get("/health").status_code == 200
        assert "Build and judge" in client.get("/").text
        assert client.get("/api/state").json()["serving"]["version"] == 3
        assert client.post("/api/rollback").json()["serving"]["version"] == 2
        assert client.post("/api/reset").json()["serving"]["version"] == 3
        assert client.post("/api/build", json={"repair": "section"}).status_code == 202
        wait(client)
        assert client.get("/api/state").json()["latest"]["version"] == 5
        again = client.post("/api/build", json={"repair": "section"})
        assert again.status_code == 409 and "already" in again.json()["detail"]
        assert client.post("/api/build", json={"repair": "rm -rf"}).status_code == 422
        assert client.post("/api/ask", json={"question_id": "q99"}).status_code == 422
        assert client.post("/api/ask", json={"question_id": "q02"}).json()["held"]["version"] == 5
