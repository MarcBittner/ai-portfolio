from fastapi.testclient import TestClient

from scalingdesk.main import app
from scalingdesk.sample import sample

client = TestClient(app)


def body(**over):
    return {**sample(), "kind": "serving", **over}


def test_compare_returns_rows_and_a_brief():
    r = client.post("/api/compare", json=body()).json()
    assert [row["gpus"] for row in r["rows"]] == [1, 2, 4, 8, 16]
    assert "Do not claim yet" in r["brief"]


def test_bad_paste_is_a_422_that_names_the_box():
    r = client.post("/api/compare", json=body(b="hello"))
    assert r.status_code == 422
    assert r.json()["detail"].startswith("Fabric B results: line 1")


def test_large_body_is_refused():
    assert client.post("/api/compare", content=b"x" * 50_000).status_code == 413
