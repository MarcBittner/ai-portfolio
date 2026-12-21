import pytest
from fastapi.testclient import TestClient

from terraform_modules_state_org_planner import explain, llm
from terraform_modules_state_org_planner.api import app

c = TestClient(app)
ALT = "account:stand-up-prod"
BLOCKED = "account:move-prod-now"


def post(path, **body):
    return c.post(path, json=body)


def test_health_and_page():
    assert c.get("/health").json()["ok"] is True
    assert "terraform-modules-state-org-planner" in c.get("/").text


def test_plan_seed_findings_and_org():
    r = post("/api/plan").json()
    kinds = [f["kind"] for f in r["findings"]]
    assert kinds == ["account_isolation", "state_location", "state_encryption", "state_lock",
                     "state_bucket", "audit_trail", "region_guardrail", "iam_least_privilege"]
    assert r["summary"]["metrics"]["accounts"] == 6
    assert r["summary"]["metrics"]["workload_accounts"] == 1
    assert r["state"]["bucket"] == "tfstate-management"
    assert any(a["name"] == "telemetry-ingest-nonprod" for a in r["org"]["ous"][2]["accounts"] +
               r["org"]["ous"][3]["accounts"])


def test_apply_without_approval_is_refused():
    r = post("/api/apply", change="state:cmk", session="t-noapprove")
    assert r.status_code == 409
    assert c.get("/api/audit?session=t-noapprove").json()["audit"][0]["action"] == "refused"


def test_blocked_change_cannot_be_approved():
    r = post("/api/approve", change=BLOCKED, session="t-blocked")
    assert r.status_code == 422 and "42" in r.json()["detail"]
    assert c.get("/api/audit?session=t-blocked").json()["audit"][0]["action"] == "refused"


def test_approve_apply_alt_splits_prod_account():
    assert post("/api/approve", change=ALT, session="t-flow").status_code == 200
    r = post("/api/apply", change=ALT, session="t-flow").json()
    assert r["before"]["accounts"] == 6 and r["after"]["accounts"] == 8
    assert r["after"]["workload_accounts"] == 3
    assert r["applied"] == [ALT]
    acts = [e["action"] for e in c.get("/api/audit?session=t-flow").json()["audit"]]
    assert acts == ["approved", "applied (simulated)"]
    left = post("/api/plan", applied=r["applied"]).json()["findings"]
    assert len(left) == 7 and "account_isolation" not in [f["kind"] for f in left]


def test_unknown_change_is_404_and_bad_state_400():
    assert post("/api/approve", change="org:nope").status_code == 404
    assert post("/api/plan", applied=["bogus"]).status_code == 400
    assert post("/api/plan", region="mars-1").status_code == 400
    assert post("/api/plan", service="Bad Name").status_code == 400


def test_render_endpoint_tracks_options():
    d = post("/api/render").json()
    versions = next(f for f in d["files"] if f["path"].endswith("versions.tf"))["content"]
    assert 'backend "s3"' in versions and "AES256" not in versions and "kms_key_id" not in versions
    assert "use_lockfile" not in versions and "tfstate-management" in versions
    fixed = post("/api/render", applied=["state:cmk", "state:lockfile", "account:stand-up-prod",
                                         "state:per-account-bucket", "iam:narrow-role"]).json()
    v = next(f for f in fixed["files"] if f["path"].endswith("versions.tf"))["content"]
    assert "accounts/telemetry-ingest-prod/prod/versions.tf" in [f["path"] for f in fixed["files"]]
    assert 'kms_key_id' in v and "use_lockfile = true" in v and "tfstate-telemetry-ingest-prod" in v
    main = next(f for f in fixed["files"] if f["path"].endswith("main.tf"))["content"]
    assert '"s3:*"' not in main and "s3:GetObject" in main


def test_explain_endpoint_offline_and_labels(monkeypatch):
    r = post("/api/explain", change=BLOCKED).json()
    assert r["source"].startswith("offline rules") and len(r["text"]) > 20
    assert post("/api/explain", change="org:nope").status_code == 404


class Reply:
    def __init__(self, text, tier="free", label=""):
        self.text, self.tier, self.label = text, tier, label


def test_model_text_with_invented_number_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: Reply("This moves 9999 resources."))
    rec = post("/api/plan").json()["findings"][0]
    out = explain.explain(rec, True)
    assert out["text"] == rec["rationale"] and "rejected" in out["source"]


def test_model_text_with_computed_numbers_is_kept_and_labelled(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: Reply("Moves 42 resources safely.", "fallback", "small CPU model"))
    rec = post("/api/plan").json()["findings"][0]
    out = explain.explain(rec, True)
    assert out["text"].startswith("Moves 42") and out["source"] == "small CPU model"


def test_no_gateway_means_offline_label(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    rec = post("/api/plan").json()["findings"][0]
    assert explain.explain(rec, True)["source"] == "offline rules (no model answered)"


def test_evidence_endpoint_changes_with_state():
    a = post("/api/evidence").json()["controls"]
    b = post("/api/evidence", applied=["state:cmk", "org:cloudtrail", "org:region-scp",
                                       "state:harden-bucket", "state:lockfile", "iam:narrow-role",
                                       ALT]).json()["controls"]
    assert all(x["status"] == "fail" for x in a)
    assert all(x["status"] == "pass" for x in b)


def test_eval_endpoint():
    assert c.get("/api/eval").json()["passed"] is True


@pytest.mark.parametrize("n", ["x" * 200])
def test_overlong_change_rejected(n):
    assert post("/api/approve", change=n).status_code == 422
