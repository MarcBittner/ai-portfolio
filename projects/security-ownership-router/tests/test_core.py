from sor import ai, engine
from sor.data import FINDINGS, FLAG_CHANGES

BY = {f["id"]: f for f in FINDINGS}


def test_severity_and_exploited_override():
    assert engine.severity(BY["F1"]) == "critical"
    assert engine.severity({**BY["F5"], "exploited": True}) == "critical"
    assert engine.severity(BY["F5"]) == "low"


def test_model_cannot_close_a_severe_finding():
    t = engine.triage(BY["F3"], "noise")
    assert t["human"] and t["route"] == "security"
    t = engine.triage({**BY["F5"], "exposure": 3, "impact": 3}, "noise")
    assert t["human"] and t["route"] == "security"


def test_low_noise_closes_and_disagreement_escalates():
    assert engine.triage(BY["F5"], "noise")["route"] == "closed"
    assert engine.triage(BY["F5"], "real")["why"] == "readers disagree"
    assert engine.triage(BY["F8"], None)["human"]


def test_posture_counts_decisions_and_fixes():
    before = engine.posture({}, {}, [])
    after = engine.posture({}, {"F8": "noise"}, ["F4", "F8"])
    state = {r["id"]: r["state"] for r in after["rows"]}
    assert state["F8"] == "closed" and state["F4"] == "fixed and validated"
    assert next(r["why"] for r in after["rows"] if r["id"] == "F8") == "a person called it noise"
    assert len(after["register"]) == len(before["register"]) - 2
    assert "cannot tell you" in engine.quarterly(after)


def test_hash_chain_detects_edit_and_truncation():
    chain = []
    for c in FLAG_CHANGES:
        chain = engine.append(chain, dict(c))
    head = chain[-1]["hash"]
    assert engine.verify(chain, head)["ok"]
    assert engine.verify(chain[:-1])["ok"] and not engine.verify(chain[:-1], head)["ok"]
    chain[1]["entry"]["approved_by"] = "Ana"
    assert engine.verify(chain, head)["broken_at"] == 2


def test_flag_alerts_only_unapproved_production():
    assert len(engine.flag_alerts(FLAG_CHANGES)) == 1


def test_brief_gate():
    assert ai.verify_brief("No customer data was accessed. We are reviewing logs.")
    assert ai.verify_brief("We fixed it. 500 tenants affected; log review open.")
    assert ai.verify_brief("We fixed the endpoint.")
    assert not ai.verify_brief("An endpoint returned another tenant's rules. We added a key check. Log review continues.")


def test_rules_gate():
    assert engine.evaluate()["gate"]
