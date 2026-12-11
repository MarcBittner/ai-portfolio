from fastapi.testclient import TestClient

from clinical_ai_reference_architecture_review import core, gateway
from clinical_ai_reference_architecture_review.api import app

c = TestClient(app)


def test_health():
    d = c.get("/health").json()
    assert d["status"] == "ok" and d["rules"] == len(core.RULES)


def test_each_guided_case_runs():
    for g in c.get("/api/config").json()["guided"]:
        d = c.post("/api/check", json={"case_id": g["id"]}).json()
        assert d["verdict"] == core.BY_ID[g["id"]]["expected"]


def test_unknown_case_404():
    assert c.post("/api/check", json={"case_id": "nope"}).status_code == 404


def test_llm_rejected_when_it_invents_a_rule(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("WHY: cites [R99]\nFIX: none [R99]", "fallback", "free"))
    case = next(x for x in core.CASES if x["expected"] == "block")
    d = c.post("/api/check", json={"case_id": case["id"], "engine": "llm"}).json()
    assert d["llm"]["ok"] and not d["llm"]["valid"] and d["verdict"] == "block"


def test_llm_not_called_for_pass(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("called")
    monkeypatch.setattr(gateway, "chat", boom)
    case = next(x for x in core.CASES if x["expected"] == "pass")
    d = c.post("/api/check", json={"case_id": case["id"], "engine": "llm"}).json()
    assert not d["llm"]["ok"]


def test_gateway_error_is_reported(monkeypatch):
    def fail(*a, **k):
        raise gateway.GatewayError("busy")
    monkeypatch.setattr(gateway, "chat", fail)
    case = next(x for x in core.CASES if x["expected"] == "block")
    assert c.post("/api/check", json={"case_id": case["id"], "engine": "llm"}).json()["llm"]["error"] == "busy"
