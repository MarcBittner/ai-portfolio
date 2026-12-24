import pytest
from fastapi.testclient import TestClient

from respin.main import app

client = TestClient(app, raise_server_exceptions=False)


def test_health_and_page():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Which passes still count" in client.get("/").text
    assert client.get("/nowhere", follow_redirects=False).headers["location"] == "/"
    assert client.get("/api/nowhere").status_code == 404


def test_two_visitors_do_not_meet(files):
    a = client.post("/api/change", json={**files, "fix": "out:ch-228"}).json()
    assert a["report"]["candidate"] == "RC5"
    assert client.get("/api/sample").json()["report"]["candidate"] == "RC4"


def test_a_result_can_be_entered(files):
    r = client.post("/api/record", json={**files, "case": "maps", "config": "c3-kite", "status": "passed"}).json()
    assert r["report"]["counts"] == 7 and r["files"]["results"].endswith("maps,c3-kite,RC4,passed\n")


@pytest.mark.parametrize("text", ["", "[]", "a", "release: {", "*x", "[" * 5000, "release: 1\nnow: [1]", "\x00"])
@pytest.mark.parametrize("name", ["release", "cases", "results", "issues"])
def test_junk_gets_an_answer_not_a_crash(files, name, text):
    r = client.post("/api/check", json={**files, name: text})
    assert r.status_code == 422 and r.json()["error"]


def test_limits(files):
    assert client.post("/api/check", json={**files, "results": "x" * 200_001}).status_code == 422
    assert client.post("/api/check", content=b"x" * 1_600_000).status_code == 413
    assert client.post("/api/check", json={"release": "x"}).status_code == 422
    assert client.post("/api/change", json={**files, "fix": "launch"}).status_code == 422


def test_windows_line_ends(files):
    r = client.post("/api/check", json={k: v.replace("\n", "\r\n") for k, v in files.items()})
    assert r.json()["report"]["counts"] == 6
