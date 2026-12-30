from fastapi.testclient import TestClient

from intake_desk.api import app

c = TestClient(app)
BASE = {"title": "Reply drafts", "unit": "Customer care", "data": ["customer"], "action": "draft",
        "affects": "customers", "vendor": True, "hours": 400, "readiness": 3}


def decide(intake, decision="approve"):
    return c.post("/api/decide", json={"intake": intake, "decision": decision, "by": "Owner",
                                       "reason": "Checked with the reviewers."})


def test_triage_names_reviewers_and_evidence():
    out = c.post("/api/triage", json=BASE).json()
    assert (out["tier"], out["lane"], out["reportable"]) == ("Medium", "light", True)
    assert {r["id"] for r in out["reviewers"]} == {"cyber", "privacy", "regulatory", "legal", "change"}


def test_approval_refused_until_evidence_is_done():
    r = decide(BASE)
    assert r.status_code == 409 and "still open" in r.json()["detail"]
    need = [e["id"] for e in c.post("/api/triage", json=BASE).json()["evidence"]]
    assert decide({**BASE, "evidence": need}).status_code == 200


def test_acting_alone_on_safety_is_never_approved():
    req = {**BASE, "data": ["grid"], "action": "act", "affects": "field",
           "evidence": ["owner", "cyber", "regulatory", "safety", "legal", "change", "test"]}
    assert c.post("/api/triage", json=req).json()["missing"] == []
    assert decide(req).status_code == 409
    assert decide(req, "park").status_code == 200


def test_report_lists_only_reportable():
    low = {**BASE, "title": "Handbook search", "data": ["internal"], "affects": "staff", "vendor": False,
           "action": "suggest"}
    out = c.post("/api/report", json={"items": [BASE, low]}).json()
    listed, rest = out["text"].split("## Not listed")
    assert out["listed"] == 1 and "Reply drafts" in listed and "Handbook search" in rest


def test_wrong_input_names_the_field():
    r = c.post("/api/triage", json={**BASE, "data": []})
    assert r.status_code == 422 and "data" in r.json()["detail"][0]["loc"]
    assert c.get("/").status_code == 200
