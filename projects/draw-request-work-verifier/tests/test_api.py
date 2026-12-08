from fastapi.testclient import TestClient

from drawverify.api import app
from drawverify.data import SCENARIOS

c = TestClient(app)


def body(sid, **kw):
    s = SCENARIOS[sid]
    return {"claimed": s["claimed"], "report": s["report"], "request_date": s["request_date"],
            "lien_waiver_signed": s["lien_waiver_signed"], "use_model": False, **kw}


def test_health_and_scenarios():
    assert c.get("/health").status_code == 200
    d = c.get("/api/scenarios").json()
    assert {s["id"] for s in d["scenarios"]} == {"clean", "overclaim", "prose"}


def test_clean_release():
    r = c.post("/api/verify", json=body("clean")).json()
    assert r["decision"] == "APPROVE"
    out = c.post("/api/release", json={"id": r["id"]})
    assert out.status_code == 200 and out.json()["released"] == 20_340_000
    assert c.post("/api/release", json={"id": r["id"]}).status_code == 409


def test_blocked_release_needs_reason_then_is_audited():
    r = c.post("/api/verify", json=body("overclaim")).json()
    assert r["decision"] == "HOLD"
    assert c.post("/api/release", json={"id": r["id"]}).status_code == 409
    assert c.post("/api/release", json={"id": r["id"], "reason": "too short"}).status_code == 409
    ok = c.post("/api/release", json={"id": r["id"], "reason": "waiver arrives by courier tomorrow"})
    assert ok.status_code == 200 and ok.json()["action"] == "release-override"
    assert c.get("/api/audit").json()["audit"][0]["draw_id"] == r["id"]


def test_claimed_mode_always_needs_reason():
    r = c.post("/api/verify", json=body("clean")).json()
    assert c.post("/api/release", json={"id": r["id"], "mode": "claimed"}).status_code == 409


def test_edit_is_caught_by_code():
    b = body("clean")
    b["claimed"] = {**b["claimed"], "FRM": 99}
    r = c.post("/api/verify", json=b).json()
    assert any(f["check"] == "OVERCLAIM" and f["where"] == "FRM" for f in r["findings"])


def test_validation():
    b = body("clean")
    assert c.post("/api/verify", json={**b, "claimed": {"FRM": 140}}).status_code == 422
    assert c.post("/api/verify", json={**b, "claimed": {"NOPE": 1}}).status_code == 422
    assert c.post("/api/verify", json={**b, "request_date": "yesterday"}).status_code == 422


def test_eval_endpoint():
    assert c.post("/api/eval", json={}).json()["passed"] is True
    assert c.post("/api/eval", json={"disable": ["LIEN_WAIVER"]}).json()["passed"] is False
    assert c.post("/api/eval", json={"disable": ["X"]}).status_code == 422
