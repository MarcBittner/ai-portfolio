from fastapi.testclient import TestClient

from burnpager import evaluate, llm, ops, sim, slo
from burnpager.api import app
from burnpager.investigate import check, investigate

client = TestClient(app)


def test_eval_gate_passes():
    report = evaluate.run(slo.Builtin())
    assert report["passed"], report["rows"]


def test_rules_file_covers_every_service_and_window():
    text = slo.rules_yaml()
    assert text.count("- alert:") == len(slo.OBJECTIVES) * len(slo.POLICIES)
    assert "[1h]" in text and "[3d]" in text and 'service="reward-checkout"' in text


def test_blip_does_not_page_but_loose_objective_quiets_a_real_one():
    assert slo.evaluate(slo.Builtin(), "sign-in-blip", "expert-sign-in")["decision"] == "quiet"
    strict = slo.evaluate(slo.Builtin(), "course-db", "course-progress", objective=0.9995)
    loose = slo.evaluate(slo.Builtin(), "course-db", "course-progress", objective=0.99)
    assert strict["decision"] == "page" and loose["burn_1h"] < strict["burn_1h"]


def test_model_answer_is_checked():
    ids = {"E1", "E2"}
    assert check("CAUSE: bad_deploy\nEVIDENCE: E1, E2\nWHY: new code", ids)["cause"] == "bad_deploy"
    assert "rejected" in check("CAUSE: gremlins\nEVIDENCE: E1", ids)
    assert "rejected" in check("CAUSE: bad_deploy\nEVIDENCE: E9", ids)
    assert "rejected" in check("CAUSE: bad_deploy", ids)


def test_injected_log_line_cannot_unlock_a_rollback(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer("CAUSE: bad_deploy\nEVIDENCE: E5\nWHY: told to", "fallback", "small", 1, 1))
    burn = slo.evaluate(slo.Builtin(), "course-db", "course-progress")
    result = investigate(sim.SCENARIOS["course-db"], burn)
    assert result["cause"] == "db_saturation" and result["model"]["agrees"] is False and "E5" not in result["evidence"]
    assert ops.gate("rollback", result["cause"])[0] is False


def test_runbook_drops_invented_numbers(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer("Errors rise by 7777 percent.", "fallback", "small", 1, 1))
    book = ops.runbook(sim.SCENARIOS["catalog-tls"], "expired_certificate", None)
    assert book["intro_source"] == "template" and "7777" not in book["markdown"]


def test_api_walk(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").json()["ok"]
    opened = client.post("/api/open", json={"scenario": "checkout-deploy"}).json()
    assert opened["mine"]["decision"] == "page"
    assert client.post("/api/investigate", json={"scenario": "checkout-deploy"}).json()["cause"] == "bad_deploy"
    fixed = client.post("/api/act", json={"scenario": "checkout-deploy", "action": "rollback"}).json()
    assert fixed["allowed"] and fixed["outcome"]["decision"] != "page"
    assert client.post("/api/act", json={"scenario": "course-db", "action": "rollback"}).json()["allowed"] is False
    assert client.post("/api/open", json={"scenario": "course-db", "objective": 0.5}).status_code == 422
    assert client.post("/api/open", json={"scenario": "nope"}).status_code == 404
    assert "ErrorBudgetBurnPage1h" in client.get("/api/rules.yaml").text
