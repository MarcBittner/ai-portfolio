
import pytest

from luthordesk import llm
from luthordesk.desk import desk
from luthordesk.evaluate import evaluate
from luthordesk.rules import check_claim


def test_rule_gate_passes_on_labelled_cases():
    out = evaluate()
    assert out["passed"], [r for r in out["rows"] if not r["passed"]]


def test_eval_endpoint(client):
    d = client.get("/api/eval").json()
    assert d["passed"] and d["cases"] == 22 and len(d["rows"]) == 8


@pytest.mark.parametrize("claim,rule", [
    ("Your income is guaranteed.", "GUARANTEE"),
    ("In back-tested results the model beat cash.", "HYPOTHETICAL"),
    ("A safe home for your savings.", "SAFETY"),
])
def test_checker_flags(claim, rule):
    assert rule in {f["rule"] for f in check_claim(claim, claim)}


def test_no_gateway_says_so(monkeypatch, client):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = client.post("/api/assets/A-101/claims/0/propose", json={}).json()
    assert out["available"] is False and "No model gateway" in out["note"]
    assert client.post("/api/assets/A-101/claims/5/propose", json={}).status_code == 404


def _gateway(monkeypatch, text):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm, "_call", lambda messages, visitor: {"choices": [{"message": {"content": text}}], "x_tier": "small"})


def test_model_wording_is_judged_by_the_same_checks(monkeypatch, client):
    _gateway(monkeypatch, "The fund will deliver 12% every year.")
    out = client.post("/api/assets/A-101/claims/1/propose", json={}).json()
    assert out["available"] and any("invents a number" in p for p in out["problems"])
    assert any("2.1" in p for p in out["problems"])
    _gateway(monkeypatch, "The fund seeks to pay investors every month, and payments can vary.")
    ok = client.post("/api/assets/A-101/claims/1/propose", json={}).json()
    assert ok["problems"] == [] and "small tier" in ok["note"]


def test_model_failure_is_reported_not_raised(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")

    def boom(messages, visitor):
        raise TimeoutError

    monkeypatch.setattr(llm, "_call", boom)
    out = llm.propose(desk.assets["A-101"], 0)
    assert out["available"] is False and "TimeoutError" in out["note"]
