import pytest
from fastapi.testclient import TestClient

from upgrader import llm
from upgrader.api import app
from upgrader.evaluate import evaluate
from upgrader.upgrade import run

client = TestClient(app)


def test_labelled_runs_pass():
    report = evaluate()
    assert report["passed"], [r for r in report["rows"] if not r["ok"]]


def test_unit_mismatch_passes_the_release_cohort_but_fails_on_site_data():
    r = run("regional", approver="op")
    checks = {c["check"]: c["ok"] for c in r["health"]}
    assert checks["Release test cohort matches"]
    assert not checks["Average risk on their patients barely moves"]
    assert r["outcome"] == "rolled back" and r["restored"] and r["active_version"] == "1.4.2"


def test_out_of_memory_resumes_without_scoring_anyone_twice():
    r = run("network", approver="op")
    assert any(s["state"] == "warn" for s in r["steps"])
    assert r["outcome"] == "upgraded" and r["active_version"] == "1.5.0"
    assert r["old_version_rows"] == r["patients"]


@pytest.mark.parametrize("fault", ["tampered", "destructive"])
def test_blocked_runs_touch_nothing(fault):
    r = run("academic", fault, approver="op")
    assert r["outcome"] == "blocked" and r["restored"] and len(r["steps"]) == 1


def test_no_approver_no_upgrade():
    assert client.post("/api/upgrade", json={"site": "academic"}).status_code == 409
    assert client.post("/api/upgrade", json={"site": "nowhere", "approver": "x"}).status_code == 404


def test_pages_and_note_without_a_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").json()["status"] == "ok"
    assert "automatic rollback" in client.get("/").text
    note = client.post("/api/note", json={"site": "regional", "approver": "op"}).json()
    assert note["tier"] == "offline" and "rolled it back" in note["text"]


def test_note_that_claims_success_after_a_rollback_is_rejected():
    assert llm.contradicts("The upgrade succeeded and is now live.", "rolled back")
    assert not llm.contradicts("We rolled it back; you are still on the old version.", "rolled back")


@pytest.mark.parametrize("site,fault", [("regional", "none"), ("behind", "none"), ("academic", "tampered"), ("academic", "destructive"), ("academic", "not_ready"), ("academic", "slow")])
def test_every_stopped_run_says_what_went_wrong(site, fault):
    r = run(site, fault, approver="op")
    assert llm.WENT_WRONG[r["reason"]] in llm.facts(r)
