import socket
import threading
import xml.etree.ElementTree as ET

import pytest
import uvicorn
from fastapi.testclient import TestClient

from releasedesk import checks, server
from releasedesk.api import app

c = TestClient(app)


def run(build, **extra):
    return c.post("/api/run", json={"build": build, **extra}).json()


def failed(result):
    return {r["id"] for r in result["results"] if not r["passed"]}


@pytest.mark.parametrize("build,verdict,expected", [
    ("4.1", "GO", set()),
    ("4.2-rc1", "NO-GO", {"fields", "mrn", "birthdate", "paging", "write-read", "latency"}),
    ("4.2-rc2", "NO-GO", {"patient-scope", "not-found"}),
    ("4.2-rc3", "GO", set()),
])
def test_release_verdict_per_build(build, verdict, expected):
    got = run(build)
    assert got["verdict"] == verdict
    assert failed(got) >= expected
    if not expected:
        assert not failed(got)


def test_every_planted_defect_is_caught_and_a_clean_build_passes():
    got = c.post("/api/prove").json()
    assert got["clean_failures"] == []
    assert [r["defect"] for r in got["rows"] if not r["caught_by"]] == []


def test_failure_carries_a_report_and_junit_counts_it():
    got = run("4.1", defects=["leak"])
    bad = next(r for r in got["results"] if r["id"] == "patient-scope")
    assert "curl -s -X GET" in bad["report"] and "Patient/p2" in bad["report"]
    suite = ET.fromstring(got["junit"])
    assert int(suite.get("failures")) == len(failed(got)) == len(suite.findall("testcase/failure"))


def test_own_check_passes_and_fails_on_the_real_answer():
    body = {"build": "4.1", "path": "Patient/p1", "field": "name.0.family", "equals": "Testwell"}
    assert c.post("/api/check", json=body).json()["passed"]
    assert not c.post("/api/check", json={**body, "equals": "Other"}).json()["passed"]
    assert c.post("/api/check", json={**body, "path": "http://x/"}).status_code == 422


def test_writes_keep_no_free_text_and_bad_input_is_refused():
    head = {"Authorization": f"Bearer {server.TOKEN}"}
    made = c.post("/fhir/4.1/Observation", headers=head,
                  json={**checks.observation(5.0, "p2"), "note": "typed by a visitor"})
    assert made.status_code == 201 and "visitor" not in made.text
    for bad in (b"{", b"[1]", b'{"resourceType":"Observation","status":"final","code":{"coding":[{"code":[]}]}}'):
        assert c.post("/fhir/4.1/Observation", headers=head, content=bad).status_code == 400
    assert c.post("/fhir/4.1/Observation", headers=head, content=b"x" * 5000).status_code == 413


def test_downloaded_file_runs_over_real_http(tmp_path):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=srv.run, daemon=True)
    thread.start()
    while not srv.started:
        thread.join(0.02)
        assert thread.is_alive()
    try:
        script = {"__name__": "downloaded"}
        exec(c.get("/download/release_checks.py").text, script)
        base = f"http://127.0.0.1:{port}/fhir"
        assert script["main"]([f"{base}/4.2-rc3", "--junit", str(tmp_path / "r.xml")]) == 0
        assert script["main"]([f"{base}/4.2-rc1"]) == 1
        assert (tmp_path / "r.xml").exists()
    finally:
        srv.should_exit = True
        thread.join(5)
