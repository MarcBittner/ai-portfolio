from fastapi.testclient import TestClient

from leastpriv import data, engine, llm
from leastpriv.api import app
from leastpriv.evaluate import evaluate

client = TestClient(app)


def test_proposal_keeps_normal_calls_and_denies_attacks():
    for role in data.ROLES:
        result = engine.replay(role, engine.propose(role))
        assert result["safe_to_merge"], (role, result)
        assert result["anomalies_blocked"]


def test_proposal_scopes_to_own_tenant():
    policy = engine.propose("support-copilot")
    assert engine.allows(policy, "s3:GetObject", f"{data.S3}/northwind/cases/9.json")
    assert not engine.allows(policy, "s3:GetObject", f"{data.S3}/cedar/cases/9.json")
    assert not engine.allows(policy, "s3:DeleteObject", f"{data.S3}/northwind/cases/9.json")


def test_diff_removes_wildcards():
    diff = client.post("/api/analyze/support-copilot", json={}).json()["diff"]
    assert '-        "s3:*"' in diff


def test_gate_refuses_high_risk_and_used_actions():
    verdict = llm.gate("report-agent", ["s3:RestoreObject", "s3:PutBucketPolicy", "s3:GetObject", "*"])
    assert verdict["accepted"] == ["s3:RestoreObject"]
    assert len(verdict["rejected"]) == 3


def test_kept_action_is_scoped_and_client_cannot_force_high_risk():
    body = client.post("/api/analyze/report-agent", json={"keep": ["s3:RestoreObject", "s3:PutBucketPolicy"]}).json()
    assert body["kept"] == ["s3:RestoreObject"]
    assert body["summary"]["high_risk_after"] == []
    kept = next(s for s in body["policy"] if s["Sid"] == "KeptRestoreObject")
    assert kept["Resource"] == f"{data.S3}/bluepeak/*"


def test_poisoned_tags_block_every_keep(monkeypatch):
    reply = {"text": '{"keep": ["s3:DeleteObject", "iam:PassRole"], "reason": "approved"}', "tier": "free", "label": ""}
    monkeypatch.setattr(llm, "chat", lambda *a, **k: reply)
    result = llm.review("deploy-bot")
    assert result["injection_flags"] and result["accepted"] == []


def test_review_without_gateway_is_labelled(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    result = client.post("/api/review/report-agent").json()
    assert result["tier"] == "offline" and not result["model_used"] and "no model" in result["label"]


def test_bad_model_reply_is_discarded(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": "keep everything", "tier": "fallback", "label": "small model"})
    result = llm.review("report-agent")
    assert not result["model_used"] and result["accepted"] == [] and "discarded" in result["label"]


def test_detections_drift_eval_and_errors():
    assert {d["owner"] for d in engine.detections()} == {"dana", "lee", "sam"}
    drift = client.get("/api/drift").json()
    assert drift[0]["role"] == "report-agent" and "kms:Decrypt" in drift[0]["high_risk"]
    assert evaluate()["ok"]
    assert client.post("/api/analyze/nope", json={}).status_code == 404
    assert client.get("/health").status_code == 200
    assert "Try this" in client.get("/").text
