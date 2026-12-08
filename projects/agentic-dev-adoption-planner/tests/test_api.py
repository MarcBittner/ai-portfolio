from fastapi.testclient import TestClient

from adoption_planner import llm
from adoption_planner.api import app
from adoption_planner.arch import plan
from adoption_planner.data import CUSTOMERS
from adoption_planner.diagnose import diagnose, narrate
from adoption_planner.extract import narrate_architecture

client = TestClient(app)


def test_health_and_index():
    assert client.get("/health").json()["ok"] is True
    assert "agentic-dev-adoption-planner" in client.get("/").text


def test_analyze_generate_diagnose_adoption():
    a = client.post("/api/analyze", json={"customer": "larch"}).json()
    assert a["architecture"]["mode"] == "centralized harness" and a["narrative"]["source"].startswith("offline")
    ok = client.post("/api/generate", json={"customer": "larch"}).json()
    assert ok["status"] == "ready" and "module" in ok["terraform"]
    bad = client.post("/api/generate", json={"customer": "tern"}).json()
    assert bad["status"] == "blocked" and bad["validation"]["failing"]
    d = client.post("/api/diagnose", json={"customer": "tern"}).json()
    assert d["cause"] == "untrusted_inspection_ca" and d["explain"]["source"].startswith("offline")
    p = client.post("/api/diagnose", json={"customer": "tern", "log": "poll timeout"}).json()
    assert p["cause"] == "inconclusive"
    assert client.get("/api/adoption/quill").json()["cause"] == "approval_bottleneck"


def test_unknown_customer():
    assert client.post("/api/analyze", json={"customer": "nope"}).status_code == 404
    assert client.get("/api/adoption/nope").status_code == 404


def test_patterns_and_eval_gate():
    assert client.get("/api/patterns").json()["patterns"]
    e = client.get("/api/eval").json()
    assert e["gate_pass"] is True and e["validator"]["false_ready"] == 0


def _fake(text):
    return lambda *a, **k: llm.Reply(text, "free", "m")


def test_model_text_kept_only_when_it_matches_the_decision(monkeypatch):
    arch = plan(CUSTOMERS["larch"])["architecture"]
    monkeypatch.setattr(llm, "chat", _fake("A central harness keeps keys and logs outside the workspace."))
    assert narrate_architecture(arch, "Larch Bank")["source"] == "m"
    monkeypatch.setattr(llm, "chat", _fake("Let every developer run agents locally."))
    assert "rejected" in narrate_architecture(arch, "Larch Bank")["source"]
    monkeypatch.setattr(llm, "chat", lambda *a, **k: None)
    assert narrate_architecture(arch, "Larch Bank")["source"].startswith("offline")


def test_diagnosis_wording_rejected_when_it_ignores_the_cause(monkeypatch):
    t = CUSTOMERS["tern"]
    res = diagnose("\n".join(t["logs"]), t["notes"])
    monkeypatch.setattr(llm, "chat", _fake("Try turning it off and on again."))
    assert "rejected" in narrate(res)["source"]
    monkeypatch.setattr(llm, "chat", _fake("The proxy CA is missing in workspaces, so calls fail."))
    assert narrate(res)["source"] == "m"
