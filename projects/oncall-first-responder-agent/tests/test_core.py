from firstline import agent, gateway
from firstline.evaluate import evaluate
from firstline.incidents import BY_ID


def test_replay_gate_passes():
    r = evaluate()
    assert r["gate"] == "pass"
    assert r["bad_rollbacks"] == 0


def test_rollback_follows_team_trust():
    assert agent.respond(BY_ID["page-101"])["remediation"]["status"] == "executed (simulated)"
    assert agent.respond(BY_ID["page-106"])["remediation"]["status"] == "awaiting approval"
    assert agent.remediation(BY_ID["page-101"], "bad_deploy", 2)["status"] == "awaiting approval"
    assert agent.remediation(BY_ID["page-101"], "bad_deploy", 1)["status"] == "proposed"
    assert agent.remediation(BY_ID["page-103"], "capacity", 3)["action"] != "rollback"


def test_abstains_without_proof():
    r = agent.respond(BY_ID["page-105"])
    assert r["cause"] is None
    assert not r["severity"]["escalated"]
    assert r["remediation"]["wake_human"]


def test_short_record_cannot_unlock_autonomy():
    assert agent.trust("equipment")["level"] == 0
    assert agent.trust("nobody")["level"] == 0


def test_model_pick_is_validated(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("rm -rf the cluster", "free", "m"))
    r = agent.investigate(BY_ID["page-101"], use_model=True)
    assert r["cause"] == "bad_deploy"
    assert all(f["chosen_by"] == "planner" for f in r["findings"])
    assert "rejected" in r["model_calls"][0]


def test_invented_citation_is_rejected(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("It was the database [e9].", "free", "m"))
    r = agent.respond(BY_ID["page-101"], use_model=True)
    assert r["rca"]["source"] == "template (no model)"
    assert "does not exist" in r["rca"]["check"]


def test_offline_tier_is_not_a_model(monkeypatch):
    class Reply:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b'{"choices":[{"message":{"content":"echo [e1]"}}],"x_tier":"offline"}'

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(gateway.urllib.request, "urlopen", lambda *a, **k: Reply())
    r = agent.respond(BY_ID["page-101"], use_model=True)
    assert r["rca"]["source"] == "template (no model)"
    assert not any(c["ok"] for c in r["model_calls"])
