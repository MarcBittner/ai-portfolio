import pytest
from fastapi.testclient import TestClient

from edcdesk.app import app
from edcdesk.engine import Refused, Study

client = TestClient(app)


def live_study():
    s = Study()
    s.validate()
    for cid in ("EC02", "EC06"):
        s.rebuild("dana", cid)
    s.go_live("dana")
    return s


def test_draft_build_fails_exactly_the_two_slips_and_cannot_go_live():
    s = Study()
    failed = {r["id"]: [c["case"] for c in r["cases"] if not c["ok"]] for r in s.validate() if not r["ok"]}
    assert failed == {"EC02": ["same day"], "EC06": ["day 210"]}
    with pytest.raises(Refused):
        s.go_live("dana")


def test_go_live_raises_the_seeded_queries():
    s = live_study()
    assert {(q["subject"], q["source"]) for q in s.queries} == {
        ("101-003", "EC01"), ("101-004", "EC05"), ("102-002", "EC02"), ("102-003", "EC03"),
        ("102-003", "EC07"), ("103-001", "EC06"), ("103-001", "EC08")}


def test_query_answer_is_limited_to_the_site_and_needs_a_reason():
    s = live_study()
    q = next(q for q in s.queries if q["subject"] == "102-003" and q["source"] == "EC03")
    with pytest.raises(Refused):
        s.answer("rivera", q["id"], "48", "transcription error")
    with pytest.raises(Refused):
        s.answer("okafor", q["id"], "48", "  ")
    with pytest.raises(Refused):
        s.answer("okafor", q["id"], "many", "transcription error")
    s.answer("okafor", q["id"], "48", "transcription error")
    s.close("dana", q["id"])
    assert s.value("102-003", "proc", "applications") == 48
    assert s.audit[-2]["old"] == "70" and s.audit_intact()


def test_audit_chain_detects_an_edit():
    s = live_study()
    s.audit[0]["who"] = "someone else"
    assert not s.audit_intact()


def test_lab_file_rejects_bad_rows_and_reconciles():
    s = live_study()
    result = s.load_lab("dana", s.state()["lab_file"])
    assert (result["loaded"], result["rejected"]) == (5, 4)
    assert result["queries_raised"] == ["101-002", "103-002"]
    assert s.load_lab("dana", s.state()["lab_file"])["queries_raised"] == []


def test_amendment_impact_matches_what_applying_it_does():
    s = live_study()
    before = s.impact()
    assert before["endpoints"][-1]["missing"] == ["fu.repeat_ablation"]
    by_check = {c["check"]: c for c in before["checks"]}
    assert by_check["EC06"]["cleared"] == ["103-001"]
    assert by_check["EC03"]["new_hits"] == ["102-001"]
    assert len(by_check["EC09"]["new_hits"]) == 10
    s.amend("dana")
    assert s.passed()
    live = {(q["subject"], q["source"]) for q in s.queries if q["status"] != "Closed"}
    assert ("102-001", "EC03") in live and ("103-001", "EC06") not in live
    assert not s.impact()["endpoints"][-1]["missing"]


def test_api_separates_visitors_and_marks_downloads_private():
    a, b = {"X-Visitor": "visitor-aaaa"}, {"X-Visitor": "visitor-bbbb"}
    client.post("/api/validate", json={"user": "dana"}, headers=a)
    assert client.get("/api/state", headers=b).json()["validated"] is False
    refused = client.post("/api/golive", json={"user": "cole"}, headers=a)
    assert refused.status_code == 409 and "may not" in refused.json()["detail"]
    for check in ("EC02", "EC06"):
        client.post("/api/rebuild", json={"user": "dana", "check": check}, headers=a)
    client.post("/api/golive", json={"user": "dana"}, headers=a)
    client.post("/api/snapshot", json={"user": "dana"}, headers=a)
    got = client.get("/api/transfer-file?visitor=visitor-aaaa")
    assert got.headers["cache-control"] == "private, no-store" and got.text.startswith("STUDYID,")
    assert client.get("/api/transfer-file?visitor=visitor-bbbb").status_code == 404
    assert client.get("/health").status_code == 200
