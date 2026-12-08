from fastapi.testclient import TestClient

from agent_pipeline.api import app

client = TestClient(app)
R = "reference-agent-service"


def h(sid):
    return {"x-session": sid}


def post(path, body, sid="t1"):
    return client.post(path, json=body, headers=h(sid))


def test_health_and_index():
    assert client.get("/health").json()["ok"] is True
    assert "agent-deployment-pipeline" in client.get("/").text


def test_analyze_preloaded_repo_offline_label():
    d = post("/api/analyze", {"repo": R}, "a1").json()
    assert d["score"] == 52 and len(d["findings"]) == 5 and not d["deploy_ready"]
    assert "offline" in d["summary"]["source"] and "52/100" in d["summary"]["text"]
    assert [g["failed"] for g in d["gates"]] == [0, 2, 2, 1, 0, 0]


def test_hardened_repo_is_deploy_ready():
    d = post("/api/analyze", {"repo": "hardened-reference"}, "a2").json()
    assert d["score"] == 100 and d["deploy_ready"] and d["ranked"] == []


def test_full_flow_and_approval_gate():
    sid = "flow"
    p = post("/api/propose", {"repo": R, "check": "AUTH-ALG"}, sid).json()
    assert post("/api/apply", {"repo": R, "proposal": p["id"]}, sid).status_code == 409
    assert post("/api/approve", {"repo": R, "proposal": p["id"], "approver": "rev"}, sid).json()["state"] == "approved"
    d = post("/api/apply", {"repo": R, "proposal": p["id"]}, sid).json()
    assert d["audit"]["score_after"] == 64 and d["assessment"]["score"] == 64
    assert client.get("/api/audit", params={"repo": R}, headers=h(sid)).json()[0]["check"] == "AUTH-ALG"
    assert post("/api/propose", {"repo": R, "check": "AUTH-ALG"}, sid).status_code == 409


def test_oversized_change_blocked_then_slice_allowed():
    sid = "big"
    p = post("/api/propose", {"repo": R, "check": "MOD-CONSUME"}, sid).json()
    assert p["state"] == "blocked" and p["blast"]["instances"] == 33 and p["slice"] == ["dev"]
    assert post("/api/approve", {"repo": R, "proposal": p["id"], "approver": "rev"}, sid).status_code == 403
    s = post("/api/propose", {"repo": R, "check": "MOD-CONSUME", "scope": p["slice"]}, sid).json()
    assert s["state"] == "proposed" and s["blast"]["instances"] == 11


def test_sessions_are_isolated_and_reset_works():
    post("/api/propose", {"repo": R, "check": "MOD-IAM"}, "iso1")
    p = post("/api/propose", {"repo": R, "check": "MOD-IAM"}, "iso1").json()
    assert p["id"] == "P-2"
    assert post("/api/propose", {"repo": R, "check": "MOD-IAM"}, "iso2").json()["id"] == "P-1"
    post("/api/reset", {"repo": R}, "iso1")
    assert post("/api/propose", {"repo": R, "check": "MOD-IAM"}, "iso1").json()["id"] == "P-1"


def test_token_verdict_changes_after_the_fix():
    sid = "tok"
    before = post("/api/token", {"repo": R, "sample": "hs256"}, sid).json()
    assert before["accepted"] and before["risks"]
    p = post("/api/propose", {"repo": R, "check": "AUTH-ALG"}, sid).json()
    post("/api/approve", {"repo": R, "proposal": p["id"], "approver": "rev"}, sid)
    post("/api/apply", {"repo": R, "proposal": p["id"]}, sid)
    after = post("/api/token", {"repo": R, "sample": "hs256"}, sid).json()
    assert not after["accepted"] and "allowlist" in after["reasons"][0]
    assert post("/api/token", {"repo": R, "sample": "valid"}, sid).json()["accepted"]
    assert not post("/api/token", {"repo": R, "sample": "expired"}, sid).json()["accepted"]


def test_unknown_inputs():
    assert post("/api/analyze", {"repo": "nope"}).status_code == 404
    assert post("/api/propose", {"repo": R, "check": "NOPE"}).status_code == 404
    assert post("/api/propose", {"repo": R, "check": "MOD-IAM", "scope": ["dev"]}, "sc").status_code == 422
    assert client.get("/api/files", params={"repo": R, "path": "x"}).status_code == 404


def test_files_endpoint_and_eval():
    assert "app/auth.py" in client.get("/api/files", params={"repo": R}).json()["paths"]
    assert client.get("/api/eval").json()["gate_passed"] is True
