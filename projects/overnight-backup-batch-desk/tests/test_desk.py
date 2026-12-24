import pytest
from fastapi.testclient import TestClient

from nightdesk import ai, data
from nightdesk.api import app
from nightdesk.engine import Refused, Shift


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "")


def resolve(shift, iid, point=""):
    for kind in ("check", "fix", "recover"):
        shift.run_step(iid, kind, point)


def test_rerun_waits_for_the_disk_fix_and_refuses_a_part_committed_job():
    s = Shift()
    with pytest.raises(Refused, match="still full"):
        s.rerun("GL_POST_LOAD")
    with pytest.raises(Refused, match="send them twice"):
        s.rerun("PAY_SETTLE")
    s.run_step("INC-2", "check")
    s.run_step("INC-2", "fix")
    s.rerun("GL_POST_LOAD")
    assert s.batch()["finish"] == "04:20" and s.batch()["slack"] == 10
    with pytest.raises(Refused):
        s.rerun("GL_POST_LOAD")


def test_working_other_alerts_first_misses_the_batch_deadline():
    s = Shift()
    resolve(s, "INC-3")
    resolve(s, "INC-2")
    assert s.batch()["slack"] < 0


def test_steps_run_in_order():
    with pytest.raises(Refused, match="Out of order"):
        Shift().run_step("INC-1", "recover")


@pytest.mark.parametrize("point,why", [("thu-2100", "after the file"), ("wed-1200", "failed"), ("", "Pick")])
def test_restore_point_must_be_good_and_older_than_the_loss(point, why):
    s = Shift()
    s.run_step("INC-5", "check")
    with pytest.raises(Refused, match=why):
        s.run_step("INC-5", "fix", point)
    s.run_step("INC-5", "fix", "wed-2100")


def test_escalation_needs_the_first_check_and_the_owning_team():
    s = Shift()
    with pytest.raises(Refused, match="first check"):
        s.escalate("INC-4", "Payments application on call")
    s.run_step("INC-4", "check")
    with pytest.raises(Refused, match="does not own"):
        s.escalate("INC-4", "Database on call")
    note = s.escalate("INC-4", "Payments application on call")["note"]
    assert "4,812 of 9,000" in note and "PAY-APP-01" in note


def test_report_counts_restarts():
    s = Shift()
    resolve(s, "INC-1")
    f = s.facts()
    assert (f["backups_scheduled"], f["backups_failed"], f["restart_rate_percent"]) == (42, 2, 50)


def test_rules_read_each_incident_log():
    for inc in data.INCIDENTS:
        assert ai.by_rules(inc["log"])["cause"] == inc["cause"], inc["id"]


def test_model_quote_must_be_in_the_log(monkeypatch):
    monkeypatch.setattr(ai, "chat", lambda *_: {"text": '{"cause":"disk","quote":"disk is completely full"}',
                                                "label": "m"})
    got = ai.read_log(data.INCIDENTS[0]["log"], "v")
    assert got["cause"] == "vss" and got["rejected"]


def test_model_note_with_new_numbers_is_dropped(monkeypatch):
    s = Shift()
    monkeypatch.setattr(ai, "chat", lambda *_: {"text": "99 backups failed.", "label": "m"})
    got = ai.handoff(s.facts(), s.plain_note(), [], "v")
    assert got["source"] == "template" and "99" in got["rejected"]


def test_api_keeps_visitors_apart():
    c = TestClient(app)
    a, b = {"x-visitor": "a"}, {"x-visitor": "b"}
    assert c.get("/health").status_code == 200
    assert c.post("/api/incidents/INC-1/step", json={"kind": "check"}, headers=a).status_code == 200
    assert c.get("/api/shift", headers=b).json()["now"] == "01:40"
    assert c.post("/api/rerun", json={"job": "PAY_SETTLE"}, headers=b).status_code == 409
    assert c.get("/api/incidents/INC-9", headers=a).status_code == 404
    assert c.post("/api/read-log", json={"text": "  "}, headers=a).status_code == 422
    assert c.post("/api/handoff", headers=a).json()["source"] == "template"
    assert "Overnight" in c.get("/").text
