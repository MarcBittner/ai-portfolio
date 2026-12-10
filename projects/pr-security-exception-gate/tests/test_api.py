from fastapi.testclient import TestClient

from pr_security_exception_gate.api import app

c = TestClient(app)


def test_health_and_config():
    assert c.get("/health").json()["status"] == "ok"
    cfg = c.get("/api/config").json()
    assert cfg["guided"] and cfg["prs"]


def test_gate_logs_evidence_and_offline_narrative():
    before = c.get("/api/evidence").json()["total"]
    d = c.post("/api/gate", json={"pr": "PR-418"}).json()
    assert d["verdict"] == "fail" and "[F2]" in d["narrative"]["text"]
    ev = c.get("/api/evidence").json()
    assert ev["total"] == before + 1 and ev["chain_ok"]
    assert ev["records"][0]["pr"] == "PR-418"
    assert "PR-418" in c.get("/api/evidence.jsonl").text


def test_guided_cases_give_expected_verdicts():
    want = ["pass", "fail", "fail", "pass-with-exceptions", "fail"]
    for g, v in zip(c.get("/api/config").json()["guided"], want, strict=True):
        assert c.post("/api/gate", json={"pr": g["pr"], "exceptions": g["exceptions"]}).json()["verdict"] == v


def test_unknown_pr_and_llm_on_pass(monkeypatch):
    assert c.post("/api/gate", json={"pr": "PR-0"}).status_code == 404
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    d = c.post("/api/gate", json={"pr": "PR-412", "engine": "llm"}).json()
    assert d["llm"]["ok"] is False and "nothing to explain" in d["llm"]["error"]


def test_llm_unreachable_is_reported(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("LLM_TIMEOUT", "2")
    d = c.post("/api/gate", json={"pr": "PR-37", "engine": "llm"}).json()
    assert d["verdict"] == "fail" and d["llm"]["ok"] is False
