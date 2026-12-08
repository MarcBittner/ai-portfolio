import json

from lifecycle import agent, llm
from lifecycle.corpus import SAMPLES
from lifecycle.tenant import Tenant


def fake(monkeypatch, text, tier="free"):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(text, tier, ""))


def test_model_fields_confirmed_or_rejected(monkeypatch):
    fake(monkeypatch, json.dumps({"kind": "joiner", "department": "Finance", "os": "mac"}))
    ev, info = agent.read_request(SAMPLES[0]["text"], Tenant.seeded(), True)
    assert ev["department"] == "Support" and info["rejected_fields"] == ["department"]
    assert "2 of 3" in info["source"]


def test_model_agreement_labelled(monkeypatch):
    fake(monkeypatch, json.dumps({"kind": "joiner", "department": "Support", "os": "mac"}))
    _, info = agent.read_request(SAMPLES[0]["text"], Tenant.seeded(), True)
    assert info["rejected_fields"] == [] and "all 3 fields agree" in info["source"]


def test_unparseable_model_reply_falls_back(monkeypatch):
    fake(monkeypatch, "sure thing")
    ev, info = agent.read_request(SAMPLES[0]["text"], Tenant.seeded(), True)
    assert ev["kind"] == "joiner" and "rejected" in info["source"]


def test_note_with_invented_number_rejected(monkeypatch):
    t = Tenant.seeded()
    plan = agent.analyze(SAMPLES[0]["text"], t, False)
    fake(monkeypatch, "This needs 99 steps.")
    n = agent.approver_note(plan, True)
    assert n["text"] == agent.template_note(plan) and "rejected" in n["source"]
    c = plan["counts"]
    fake(monkeypatch, f"Joiner with {c['steps']} steps across {c['systems']} systems.")
    assert agent.approver_note(plan, True)["text"].startswith("Joiner with")


def test_offline_tier_is_not_used(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    assert llm.enabled()


def test_note_claiming_completion_rejected(monkeypatch):
    plan = agent.analyze(SAMPLES[0]["text"], Tenant.seeded(), False)
    c = plan["counts"]
    fake(monkeypatch, f"All {c['steps']} steps were successfully implemented.")
    n = agent.approver_note(plan, True)
    assert n["text"] == agent.template_note(plan)
