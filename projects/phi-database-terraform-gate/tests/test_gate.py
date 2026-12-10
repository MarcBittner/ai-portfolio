from fastapi.testclient import TestClient

from phigate import evaluate, model, rules
from phigate.api import app
from phigate.samples import SAMPLES

client = TestClient(app)
PUBLIC = SAMPLES["public"]["plan"]


def test_labelled_cases_and_fixes():
    r = evaluate.run()
    assert r["gate_correct"] == r["total"]
    assert r["fixes_ok"] == r["fixes_total"] > 0
    assert r["baseline_correct"] < r["total"]


def test_public_database_is_blocked_then_fixed_then_approvable():
    assert client.post("/api/review", json={"plan": PUBLIC}).json()["verdict"] == "block"
    assert not client.post("/api/approve", json={"plan": PUBLIC, "approver": "a"}).json()["approved"]
    fix = client.post("/api/fix", json={"plan": PUBLIC}).json()
    assert fix["accepted"]
    assert "+  publicly_accessible = false" in fix["diff"]
    assert client.post("/api/approve", json={"plan": fix["plan"], "approver": "a"}).json()["approved"]


def test_bad_fix_is_rejected():
    r = client.post("/api/bad-fix", json={"plan": PUBLIC}).json()
    assert not r["accepted"]


def test_fix_cannot_invent_resources_or_widen_access():
    assert not rules.verify(PUBLIC, {"aws_db_instance.ghost": {"publicly_accessible": False}})["accepted"]
    assert not rules.verify(PUBLIC, {"aws_security_group_rule.analyst_access": {"cidr_blocks": ["10.0.0.0/8"]}})["accepted"]
    assert not rules.verify(PUBLIC, {"aws_db_instance.members": {"publicly_accessible": False}})["accepted"]
    assert not rules.verify(PUBLIC, None)["accepted"]


def test_rename_has_no_code_fix():
    assert client.post("/api/fix", json={"plan": SAMPLES["rename"]["plan"]}).status_code == 409


def test_model_fix_and_note_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert not client.post("/api/model-fix", json={"plan": PUBLIC}).json()["accepted"]
    assert "written by code" in client.post("/api/note", json={"plan": PUBLIC}).json()["source"]


def test_note_checks():
    assert model.note_problem("This is safe to apply.", PUBLIC)
    assert model.note_problem("aws_db_instance.ghost is public.", PUBLIC)
    assert not model.note_problem("aws_db_instance.members gets a public address.", PUBLIC)


def test_bad_input():
    assert client.post("/api/review", json={"plan": {}}).status_code == 422
    assert client.get("/health").json()["status"] == "ok"
