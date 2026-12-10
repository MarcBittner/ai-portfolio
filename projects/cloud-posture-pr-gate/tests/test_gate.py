from fastapi.testclient import TestClient

from posturegate import evidence, llm
from posturegate.api import app
from posturegate.evaluate import run
from posturegate.gate import apply_fixes, check_proposal, scan, verdict
from posturegate.samples import CLIPS_GOOD, SAMPLES

client = TestClient(app)


def rules(key):
    s = SAMPLES[key]
    return sorted(f.rule for f in scan(s["files"], s["usage"]))


def test_eval_gate():
    assert run()["passed"]


def test_samples():
    assert rules("214") == ["IAM-WIDE", "S3-PUBLIC"]
    assert rules("215") == ["DATA-PLAIN", "LB-NO-WAF", "NET-OPEN"]
    assert rules("216") == ["GCS-PUBLIC", "K8S-PRIV"]
    assert rules("217") == []


def test_fixes_turn_fail_into_pass():
    for s in SAMPLES.values():
        fixed = apply_fixes(s["files"], s["usage"])
        assert verdict(scan(fixed, s["usage"])) == "pass"


def test_fix_keeps_the_service_reachable():
    fixed = apply_fixes(SAMPLES["215"]["files"])
    assert "from_port   = 443" in fixed["teleop.tf"]


def test_proposals_must_survive_the_gate():
    s = SAMPLES["214"]
    address = "aws_iam_role_policy.clip_uploader"
    good = CLIPS_GOOD[CLIPS_GOOD.index('resource "aws_iam_role_policy"') :]
    ok, _ = check_proposal(s["files"], address, "IAM-WIDE", good, s["usage"])
    assert ok
    greedy = good.replace('["s3:PutObject"]', '["s3:PutObject", "s3:DeleteObject"]')
    ok, why = check_proposal(s["files"], address, "IAM-WIDE", greedy, s["usage"])
    assert not ok and "never used" in why
    assert not check_proposal(s["files"], address, "IAM-WIDE", "", s["usage"])[0]


def test_unreadable_file_fails_closed():
    r = client.post("/api/gate", json={"files": {"a.tf": 'resource "x" "y" {'}})
    assert r.status_code == 422
    r = client.post("/api/gate", json={"files": {"a.tf": "module {}"}})
    assert r.status_code == 422


def test_evidence_chain_detects_edits():
    h = {"x-session": "t1"}
    for key in ("214", "217"):
        client.post("/api/gate", json={"sample": key}, headers=h)
    data = client.get("/api/evidence", headers=h).json()
    assert data["intact"] and [r["verdict"] for r in data["records"]] == ["fail", "pass"]
    assert not client.post("/api/evidence/tamper-test", headers=h).json()["intact"]
    assert not evidence.verify(data["records"][1:])[0]


def test_works_without_a_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    body = {"sample": "214", "rule": "S3-PUBLIC",
            "address": "aws_s3_bucket_public_access_block.robot_clips"}
    assert client.post("/api/explain", json=body).json()["source"] == "built-in"
    assert client.post("/api/model-fix", json=body).json()["accepted"] is False


def test_note_guard():
    assert llm.bad_note("This is a false positive.")
    assert not llm.bad_note("An attacker could list and download every recording.")


def test_page_and_health():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Cloud posture PR gate" in client.get("/").text
