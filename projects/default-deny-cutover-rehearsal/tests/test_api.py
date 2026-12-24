from fastapi.testclient import TestClient

from cutover import net, rehearse
from cutover.main import MAX_BODY, app

client = TestClient(app)


def sample():
    return client.get("/api/sample").json()["files"]


def test_the_guided_path_over_http():
    running = sample()
    first = client.post("/api/rehearse", json={"files": running}).json()
    assert first["waves"][1]["verdict"] == "HOLD"
    desk = {first["waves"][1]["strays"][0]["key"]: "keep"}
    got = client.post("/api/rules", json={"files": running, "wave": 2, "decisions": desk}).json()
    again = client.post("/api/rehearse", json={"files": got["files"], "decisions": desk}).json()
    assert again["waves"][1]["verdict"] == "GO"
    script = client.post("/api/script", json={"running": running, "files": got["files"], "wave": 2})
    assert {p["device"] for p in script.json()["parts"]} == {"fw-campus", "fw-colo", "aws"}
    assert script.headers["cache-control"] == "private, no-store"


def test_bad_input_is_a_422_with_a_sentence():
    r = client.post("/api/rehearse", json={"files": {}})
    assert r.status_code == 422 and r.json()["detail"] == "There is no firewall or cloud file"
    r = client.post("/api/rehearse", json={"files": {"a.txt": "x"}})
    assert r.status_code == 422 and ".cfg" in r.json()["detail"]
    assert client.post("/api/rules", json={"files": sample(), "wave": 9}).status_code == 422
    assert client.post("/api/rehearse", content=b"nope").status_code == 422


def test_too_much_is_refused():
    r = client.post("/api/rehearse", content=b" " * (MAX_BODY + 1))
    assert r.status_code == 413


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_work_without_end_is_stopped_with_a_sentence(monkeypatch):
    monkeypatch.setattr(net, "SECONDS", 0)
    r = client.post("/api/rehearse", json={"files": sample()})
    assert r.status_code == 422 and "takes too long" in r.json()["detail"]


def test_a_fault_of_the_server_is_a_sentence_too(monkeypatch):
    monkeypatch.setattr(rehearse, "rehearse", lambda *_: 1 / 0)
    r = TestClient(app, raise_server_exceptions=False).post("/api/rehearse", json={"files": sample()})
    assert r.status_code == 500 and "could not be calculated" in r.json()["detail"]
