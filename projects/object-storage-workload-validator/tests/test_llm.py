import json

from osv import llm, plan, profile
from osv.samples import SAMPLES


def fake(monkeypatch, reply, tier="fallback"):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm, "_gateway", lambda s, p, v, n: (reply, tier, "small model"))


def test_valid_proposal_adds_only_verified_feature(monkeypatch):
    text = SAMPLES[2]["text"] + " Auditors need old copies kept."
    fake(monkeypatch, json.dumps({"pattern": "media_archive", "features": [
        {"name": "versioning", "quote": "Auditors need old copies"}, {"name": "replication", "quote": "second region"}]}))
    r = plan.analyze(text, use_model=True)
    assert "versioning" in r["profile"]["features"] and "replication" not in r["profile"]["features"]
    assert r["model"]["tier"] == "fallback" and r["model"]["ran"]


def test_invalid_json_falls_back_with_label(monkeypatch):
    fake(monkeypatch, "I think it needs versioning!")
    r = plan.analyze(SAMPLES[2]["text"], use_model=True)
    assert r["model"]["ran"] is False and "not valid JSON" in r["model"]["label"]
    assert r["profile"]["features"] == profile.extract(SAMPLES[2]["text"]).features


def test_offline_tier_is_not_used(monkeypatch):
    fake(monkeypatch, '{"features": []}', tier="offline")
    assert plan.analyze(SAMPLES[2]["text"])["model"]["ran"] is False


def test_narration_rejects_invented_number(monkeypatch):
    f = {"verdict": "blocked_on_product", "passed": 5, "total": 6, "pattern": "ai training", "capacity_tb": 2000, "gaps": ["versioning"], "other_failures": 0}
    fake(monkeypatch, "Only 5 of 6 passed and 99 engineers are needed.")
    r = llm.narrate(f)
    assert not r.ok and "versioning" in r.text and "rejected" in r.label
    fake(monkeypatch, "5 of 6 checks passed; versioning is a product gap.")
    assert llm.narrate(f).ok
