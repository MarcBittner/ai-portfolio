from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from fixreach.main import app

client = TestClient(app)


def sample():
    return client.get("/api/sample").json()["files"]


def test_health():
    assert client.get("/health").status_code == 200


def test_refused_promotion_is_a_409_and_changes_nothing():
    files = sample()
    reply = client.post("/api/promote", json={"files": files, "service": "exporter", "env": "dev"})
    assert reply.status_code == 200 or "signature" in reply.json()["message"]
    after = client.post("/api/shortcut", json={"files": files}).json()["files"]
    reply = client.post("/api/promote", json={"files": after, "service": "exporter", "env": "dev"})
    assert reply.status_code == 409
    assert "signature" in reply.json()["message"]


def test_broken_file_is_a_422_that_names_it():
    files = sample() | {"scan.json": "{"}
    reply = client.post("/api/evaluate", json={"files": files})
    assert reply.status_code == 422
    assert reply.json()["file"] == "scan.json"


def test_wrong_shapes_and_oversize_are_refused():
    for body in ({}, {"files": 3}, {"files": {"a": 1}}, {"files": {"a": "x" * 2_100_000}}):
        assert client.post("/api/evaluate", json=body).status_code in (413, 422)
    assert client.post("/api/evaluate", content=b"not json").status_code == 422


def test_two_visitors_do_not_see_each_other():
    files = sample()

    def visit(action):
        return client.post(f"/api/{action}", json={"files": files}).json()

    with ThreadPoolExecutor(8) as pool:
        replies = list(pool.map(visit, ["plan", "evaluate"] * 8))
    assert {r["report"]["headline"]["exposed"] for r in replies[::2]} == {0}
    assert {r["headline"]["exposed"] for r in replies[1::2]} == {11}
    assert client.get("/api/sample").json()["files"] == files


def test_an_unreadable_file_is_explained_in_plain_words():
    for text, words in (("", "the file is empty"), ("{", "not valid JSON, line 1")):
        reply = client.post("/api/evaluate", json={"files": sample() | {"scan.json": text}})
        assert words in reply.json()["message"]
