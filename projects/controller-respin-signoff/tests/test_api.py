import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from respin import main, plan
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


def test_large_checks_wait_for_each_other(files, monkeypatch):
    """Two very large releases at once once took more memory than the container has."""
    running, most, real = [], [], plan.report

    def slow(f):
        running.append(1)
        most.append(len(running))
        time.sleep(0.05)
        running.pop()
        return real(f)

    monkeypatch.setattr(plan, "report", slow)
    with ThreadPoolExecutor(4) as pool:
        codes = list(pool.map(lambda _: client.post("/api/check", json=files).status_code, range(4)))
    assert codes == [200] * 4 and max(most) == 1


def test_the_first_page_does_not_wait_for_a_large_check():
    client.get("/api/sample")
    with main.ONE_AT_A_TIME:
        assert client.get("/api/sample").json()["report"]["candidate"] == "RC4"
