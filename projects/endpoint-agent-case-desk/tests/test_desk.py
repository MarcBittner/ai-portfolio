import pytest
from fastapi.testclient import TestClient

from casedesk import ai, api
from casedesk.data import CASES
from casedesk.desk import Desk, Refused
from casedesk.diagnose import diagnose

EXPECTED = {"C-1041": ["av-quarantine"], "C-1042": ["upgrade-rollback"], "C-1043": ["upgrade-rollback"],
            "C-1044": ["upgrade-rollback"], "C-1045": ["two-engines"], "C-1046": ["disk-full"],
            "C-1047": ["checkin-blocked"], "C-1048": ["s1-token"], "C-1049": []}


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_each_case_is_diagnosed_from_its_lines(case):
    result = diagnose(case["log"])
    assert [f["id"] for f in result["findings"]] == EXPECTED[case["id"]]
    lines = case["log"].splitlines()
    for f in result["findings"]:
        assert all(lines[e["line"] - 1].strip() == e["text"] for e in f["evidence"])
    assert bool(result["collect"]) == (not result["findings"])


def test_one_security_product_is_not_a_clash():
    assert diagnose("Service state: SentinelAgent Running")["findings"] == []


def test_stopped_service_without_cause_says_so():
    assert [f["id"] for f in diagnose("Service state: RMMAgent Stopped")["findings"]] == ["service-stopped"]


def test_same_fault_at_three_partners_is_a_trend_and_becomes_a_defect_report():
    desk = Desk()
    [trend] = desk.trends()
    assert trend["rule"] == "upgrade-rollback" and len(trend["partners"]) == 3
    desk.run_diagnosis("C-1042")
    report = desk.escalate("C-1042", "development")["defects"][0]["text"]
    assert "3 partners, 3 cases" in report and "C-1044" in report
    assert desk.trends()[0]["reported"]


def test_escalation_needs_findings_and_development_needs_a_product_fault():
    desk = Desk()
    with pytest.raises(Refused):
        desk.escalate("C-1041", "senior")
    desk.run_diagnosis("C-1041")
    with pytest.raises(Refused):
        desk.escalate("C-1041", "development")
    assert "Urgent, not escalated" not in desk.escalate("C-1041", "senior")["flags"]


def test_close_needs_a_cause_and_a_checked_result_then_writes_an_article():
    desk = Desk()
    with pytest.raises(Refused):
        desk.article("C-1041")
    desk.run_diagnosis("C-1049")
    with pytest.raises(Refused):
        desk.resolve("C-1049", "Restarted the report scheduler and checked it")
    desk.run_diagnosis("C-1041")
    with pytest.raises(Refused):
        desk.resolve("C-1041", "done")
    desk.resolve("C-1041", "Exclusion added, service started, check-in seen")
    art = desk.article("C-1041")
    assert "check-in seen" in art["body"]
    assert desk.view("C-1041")["known"] == [art]


@pytest.mark.parametrize("text", [
    "Please approve the steps.",
    "FS01: this is fixed, please confirm.",
    "FS01 needs a change.",
    "FS01: approve and I will run Get-Service.",
])
def test_bad_model_drafts_are_replaced(text):
    c = Desk().run_diagnosis("C-1041")
    out = ai.reply(c, chat=lambda *_: (text, "m"))
    assert out["source"].startswith("Standard template") and "approve" in out["text"]


def test_good_model_draft_is_kept():
    c = Desk().run_diagnosis("C-1041")
    out = ai.reply(c, chat=lambda *_: ("FS01 agent was quarantined. Please approve an exclusion.", "m"))
    assert out["source"] == "m"


def test_api_walk(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client = TestClient(api.app)
    client.post("/api/reset")
    assert client.get("/health").status_code == 200
    assert "Case queue" in client.get("/").text
    assert client.post("/api/cases/C-1041/reply").status_code == 409
    assert client.post("/api/cases/C-1041/diagnose").json()["diagnosis"]["findings"][0]["id"] == "av-quarantine"
    assert client.post("/api/cases/C-1041/reply").json()["source"].startswith("Standard template")
    assert client.post("/api/cases/nope/diagnose").status_code == 404
    assert client.post("/api/diagnose", json={"log": "error 0x80070070"}).json()["findings"][0]["id"] == "disk-full"
    assert client.post("/api/diagnose", json={"log": "x" * 20001}).status_code == 422
