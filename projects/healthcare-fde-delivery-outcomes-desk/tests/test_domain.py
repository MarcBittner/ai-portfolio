from fastapi.testclient import TestClient

from fdedesk import domain
from fdedesk.api import app

c = TestClient(app)


def test_critical_path_is_longest_chain():
    s = domain.schedule("ridgeline")
    assert s["finish"] == 15
    assert s["critical_path"] == ["discovery", "ingest", "ehr", "safety", "live"]


def test_understaffed_team_slips():
    assert domain.team_view("harbor")["slip"] > 0
    assert domain.team_view("ridgeline")["slip"] == 0


def test_signoff_blocks_unmet_criteria():
    rows = domain.signoff("harbor")
    assert not all(r["ok"] for r in rows)
    assert not next(r for r in rows if "Data integrity" in r["criterion"])["ok"]


def test_move_refused_when_lender_slips():
    r = domain.move("meridian", "harbor", 2)
    assert not r["accepted"]


def test_suggest_helps_the_late_team():
    s = domain.best_move()
    assert s["to"] == "harbor" and s["gain"] > 0
    assert s["after_late_weeks"] < s["before_late_weeks"]


def test_retention_risk_high_for_late_low_nps():
    o = domain.outcome_view("harbor")
    assert o["retention_risk"] == "high"
    assert domain.outcome_view("alpine")["retention_risk"] == "low"


def test_api():
    assert c.get("/health").status_code == 200
    assert c.get("/api/team/nope").status_code == 404
    assert c.post("/api/move", json={"frm": "x", "to": "y"}).status_code == 422
    assert c.get("/api/team/harbor").json()["outcome"]["team"] == "harbor"
