import pytest
from fastapi.testclient import TestClient

from periodesk.api import app

c = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    c.post("/api/reset")


def control(cid):
    return next(x for x in c.get("/api/state").json()["controls"] if x["id"] == cid)


def test_period_verdicts():
    got = {x["id"]: x["verdict"] for x in c.get("/api/state").json()["controls"]}
    assert {k for k, v in got.items() if v != "holds"} == {"IAM-1", "ENC-1", "SEC-1"}
    assert [s["status"] for s in control("IAM-1")["bad"]] == ["late"]
    assert [s["status"] for s in control("ENC-1")["bad"]] == ["failed"]
    assert [s["status"] for s in control("SEC-1")["bad"]] == ["missing"]


def test_fixing_today_does_not_erase_the_exception():
    assert c.post("/api/controls/SEC-1/collect").status_code == 409
    assert c.post("/api/controls/SEC-1/plan", json={"owner": "SRE lead", "due": "2026-12-22"}).status_code == 200
    assert c.post("/api/controls/SEC-1/collect").status_code == 200
    assert control("SEC-1")["verdict"] == "exception"
    assert c.post("/api/controls/SEC-1/respond", json={"text": "Rotation job was disabled; it is restored and alerts."}).status_code == 200
    assert control("SEC-1")["verdict"] == "exception, response written"


def test_customer_answer_never_claims_a_control_with_an_exception():
    bad = c.get("/api/answer/SEC-1").json()["answer"]
    assert "did not operate as described" in bad and "completed on time" not in bad
    assert "completed on time and passed" in c.get("/api/answer/IAM-2").json()["answer"]


def test_plan_needs_named_owner_and_a_later_date():
    assert c.post("/api/controls/SEC-1/plan", json={"owner": "someone", "due": "2026-12-22"}).status_code == 409
    assert c.post("/api/controls/SEC-1/plan", json={"owner": "SRE lead", "due": "2026-12-15"}).status_code == 409
    assert c.post("/api/controls/SEC-1/plan", json={"owner": "SRE lead"}).status_code == 409
    assert c.post("/api/controls/IAM-2/plan", json={"owner": "SRE lead", "due": "2026-12-22"}).status_code == 409


def test_vulnerabilities_rank_by_exposure_and_customer_impact():
    ids = [v["id"] for v in c.get("/api/state").json()["vulns"]]
    assert ids[:2] == ["V-31", "V-34"] and ids.index("V-34") < ids.index("V-33")


def test_brief_follows_the_state():
    assert "5 of 8 controls" in c.get("/api/state").json()["brief"]["lines"][0]
    assert c.post("/api/vulns/V-31/assign", json={"owner": "SRE lead"}).status_code == 200
    assert "No owner: V-35." in c.get("/api/state").json()["brief"]["lines"]
