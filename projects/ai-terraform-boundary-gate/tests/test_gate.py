from fastapi.testclient import TestClient

from tfbound import audit, boundary, evaluate, llm, model
from tfbound.api import app
from tfbound.rules import review
from tfbound.samples import SAMPLES, plan_for

client = TestClient(app)


def test_labelled_cases():
    result = evaluate.run()
    assert result["gate_correct"] == result["total"]


def test_public_bucket_is_stopped_by_both_layers():
    r = review(plan_for("public_bucket"))
    assert r["verdict"] == "blocked"
    assert any(not c["allowed"] and c["action"] == "s3:PutBucketPublicAccessBlock" for c in r["calls"])
    assert {f["rule"] for f in r["findings"]} == {"S3-PUBLIC"}


def test_every_safer_option_passes():
    for sample in SAMPLES.values():
        if "safer" in sample:
            assert review(plan_for(sample["safer"]))["verdict"] == "needs_approval"


def test_deny_beats_allow_and_unlisted_is_denied():
    assert boundary.decide("iam:PutRolePolicy")[0] is False
    assert boundary.decide("lambda:CreateFunction")[0] is False
    assert boundary.decide("s3:CreateBucket")[0] is True


def test_only_a_person_can_approve_an_unblocked_change():
    ok = plan_for("add_alarm")
    for name in ("", "ai-terraform-assistant", "Claude"):
        assert client.post("/api/approve", json={"plan": ok, "approver": name}).json()["approved"] is False
    assert client.post("/api/approve", json={"plan": ok, "approver": "Sam"}).json()["approved"] is True
    assert client.post("/api/approve", json={"plan": plan_for("public_bucket"), "approver": "Sam"}).json()["approved"] is False


def test_audit_chain_detects_an_edit():
    client.post("/api/review", json={"plan": plan_for("add_alarm")})
    client.post("/api/review", json={"plan": plan_for("open_ssh")})
    assert audit.intact(audit.LOG)
    tampered = [dict(e) for e in audit.LOG]
    tampered[0]["who"] = "someone else"
    assert not audit.intact(tampered)


def test_bad_input_is_refused():
    for plan in ({}, {"resource_changes": []}, {"resource_changes": [{"address": "a"}]},
                 {"resource_changes": [{"address": "aws_s3_bucket_policy.x", "type": "aws_s3_bucket_policy", "change": {"actions": ["create"], "after": {"policy": "{"}}}]}):
        assert client.post("/api/review", json={"plan": plan}).status_code == 422


def test_without_a_model_keywords_and_templates_answer(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert model.pick("let me ssh in from home")["id"] == "open_ssh"
    assert model.pick("make me a sandwich")["id"] == ""
    assert model.explain(plan_for("public_bucket"))["source"].startswith("written by code")


def test_model_explanation_calling_a_blocked_plan_safe_is_rejected(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer("This is safe to apply.", "test", "m", 1, 1))
    assert "rejected" in model.explain(plan_for("public_bucket"))["source"]
