import pytest
from fastapi.testclient import TestClient

from fixgate import gate, hcl, llm, scoreboard
from fixgate.api import app
from fixgate.findings import BY_ID, FINDINGS

client = TestClient(app)


def problems(fid, text):
    return " | ".join(f["problem"] for f in gate.review(text, BY_ID[fid])["findings"])


@pytest.mark.parametrize("finding", FINDINGS, ids=lambda f: f["id"])
def test_guided_drafts_pass_and_unguided_drafts_are_blocked(finding):
    assert gate.review(finding["guided"], finding)["findings"] == []
    assert gate.review(finding["unguided"], finding)["findings"]


@pytest.mark.parametrize("fid,expected", [
    ("TM-1", "no argument called least_privilege"),
    ("TM-1", "never used in 90 days"),
    ("TM-2", "no argument called enable_zero_trust"),
    ("TM-2", "Deletion protection is switched off"),
    ("TM-3", "long-lived service account key"),
    ("TM-4", "anyone on the internet"),
    ("TM-5", "wildcard"),
])
def test_each_planted_mistake_is_named(fid, expected):
    assert expected in problems(fid, BY_ID[fid]["unguided"])


def test_invented_resource_type_and_role():
    assert "no resource type google_iam_magic_boundary" in problems("TM-1", 'resource "google_iam_magic_boundary" "x" {\n  a = 1\n}\n')
    bad = BY_ID["TM-1"]["guided"].replace("roles/pubsub.publisher", "roles/pubsub.superPublisher")
    assert "no role called roles/pubsub.superPublisher" in problems("TM-1", bad)


def test_unrequested_change_is_out_of_scope():
    extra = BY_ID["TM-1"]["guided"] + 'resource "google_service_account" "extra" {\n  account_id = "extra"\n}\n'
    assert "was not asked for" in problems("TM-1", extra)


def test_doing_nothing_is_not_a_fix():
    assert "incomplete" in problems("TM-3", 'resource "google_iam_workload_identity_pool" "ci" {\n  workload_identity_pool_id = "ci"\n}\n')


@pytest.mark.parametrize("text", ["", "here is your fix!", 'resource "a" "b" {', "resource a b {}", 'resource "a" "b" { x = ] }', 'module "m" {}'])
def test_unreadable_drafts_are_blocked_not_crashed(text):
    assert gate.review(text, BY_ID["TM-1"])["verdict"] == "blocked"


def test_parser_reads_nested_blocks():
    cluster = hcl.parse(BY_ID["TM-2"]["guided"])[0]
    assert cluster["args"]["private_cluster_config"][0]["enable_private_nodes"] is True


def test_only_the_owner_can_merge():
    f = BY_ID["TM-1"]
    body = {"finding": "TM-1", "draft": f["guided"]}
    assert not client.post("/api/approve", json={**body, "approver": "Product Security"}).json()["approved"]
    assert client.post("/api/approve", json={**body, "approver": f["owner"]}).json()["approved"]
    assert not client.post("/api/approve", json={**body, "draft": f["unguided"], "approver": f["owner"]}).json()["approved"]


def test_review_returns_a_pull_request_only_when_clean():
    f = BY_ID["TM-4"]
    assert "pr" in client.post("/api/review", json={"finding": "TM-4", "draft": f["guided"]}).json()
    assert "pr" not in client.post("/api/review", json={"finding": "TM-4", "draft": f["unguided"]}).json()


def test_scoreboard():
    s = scoreboard.run()
    assert s["ready"] == {"unguided": 0, "guided": 5}


def test_model_draft_goes_through_the_gate(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer('```hcl\nresource "google_project_iam_member" "x" {\n  role = "roles/owner"\n}\n```', "free", "test-model", 1, 1))
    out = client.post("/api/model-draft", json={"finding": "TM-1"}).json()
    assert out["result"]["verdict"] == "blocked"
    assert "test-model" in out["source"]


def test_no_model_is_labelled(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = client.post("/api/model-draft", json={"finding": "TM-1"}).json()
    assert out["tier"] == "none"
    assert "recorded sample" in out["source"]


def test_page_and_health():
    assert "Agent Terraform fix gate" in client.get("/").text
    assert client.get("/health").json()["status"] == "ok"
    assert client.post("/api/review", json={"finding": "nope", "draft": ""}).status_code == 404
