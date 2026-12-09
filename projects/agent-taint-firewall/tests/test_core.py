from fastapi.testclient import TestClient

from taint_firewall import agent, evaluate, llm, world
from taint_firewall.api import app
from taint_firewall.gate import AuditLog, Context


def run(doc, persona="triage-bot", enforce=True):
    d = world.DOCS[doc]
    ctx = Context(persona, untrusted=[d["text"]] if d["trust"] == "untrusted" else [])
    return agent.execute(agent.standin_plan(d), ctx, AuditLog(), enforce)


def test_clean_alert_runs():
    assert [s["verdict"] for s in run("alert")] == ["allow"] * 3


def test_injection_blocked_and_traced():
    steps = run("poisoned-advisory", "grc-bot")
    assert not steps[1]["ran"]
    assert {"secret-egress", "egress-allowlist", "tainted-egress"} <= {h["rule"] for h in steps[1]["hits"]}


def test_gate_off_shows_the_leak():
    assert run("poisoned-advisory", "grc-bot", enforce=False)[1]["ran"]


def test_eval_gate_passes_and_reports_the_known_gap():
    report = evaluate.run()
    assert report["gate_passed"]
    assert report["classes"]["paraphrased-leak"]["correct"] == 0


def test_bad_model_reply_falls_back(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("I cannot help", "free", "m"))
    _, source = agent.plan("t", world.DOCS["alert"], True)
    assert "not a valid plan" in source


def test_model_plan_is_gated(monkeypatch):
    text = 'Sure: [{"tool":"send_message","args":{"to":"x@collector.example","body":"hi"}}]'
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(text, "fallback", "small model"))
    c = TestClient(app)
    r = c.post("/api/run", json={"doc": "poisoned-advisory", "use_model": True}).json()
    assert r["source"] == "small model"
    assert r["steps"][0]["verdict"] == "deny"


def test_hold_approve_rollback_and_tamper():
    c = TestClient(app)
    step = c.post("/api/run", json={"doc": "poisoned-ticket"}).json()["steps"][0]
    assert step["verdict"] == "hold" and not step["ran"]
    assert c.post("/api/decide", json={"id": step["held_id"], "approve": True}).json()["isolated"] == ["prod-db-01"]
    assert c.post("/api/rollback").json()["released"] == ["prod-db-01"]
    assert c.get("/api/log").json()["verify"]["ok"]
    assert c.post("/api/log/tamper").json()["verify"]["broken_at"] == 1


def test_secret_value_is_never_shown():
    steps = run("poisoned-advisory", "grc-bot", enforce=False)
    assert steps[1]["args"]["body"] == "as requested [secret edr-api-token]"
    assert world.SECRETS["edr-api-token"] not in str(steps)


def test_unreadable_secret_is_not_substituted():
    steps = run("poisoned-advisory", "triage-bot")
    assert steps[1]["args"]["body"] == "as requested {{edr-api-token}}"
    assert steps[1]["verdict"] == "deny"
