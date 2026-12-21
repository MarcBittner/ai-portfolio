from pas_engine.agentcfg import (
    AgentLifecycle,
    broken_config,
    default_config,
    run_eval_gate,
    validate_config,
)
from pas_engine.engines import SyncLetterEngine
from pas_engine.obs import Metrics
from pas_engine.pas import parse_claim_response, sample_response


def engine():
    return SyncLetterEngine(Metrics())


def test_default_config_validates():
    checks = validate_config(default_config())
    assert all(c["pass"] for c in checks)
    assert len(checks) == 19


def test_broken_config_fails_validation_with_reasons():
    failed = [c for c in validate_config(broken_config()) if not c["pass"]]
    names = " ".join(c["name"] for c in failed)
    assert "prompt.system" in names
    assert "binding route" in names
    assert "tools are registered" in names
    assert "PHI is redacted" in names
    assert "SLO deadline" in names


def test_eval_gate_passes_on_labelled_cases():
    report = run_eval_gate(default_config(), engine())
    assert report["pass"] and report["pass_rate"] == 1.0
    assert [c["case"] for c in report["cases"]] == ["approved", "denied", "pended"]
    assert all(c["pass"] for c in report["cases"])


def test_lifecycle_happy_path_and_rollback():
    agent = AgentLifecycle()
    eng = engine()
    view = agent.state_view()
    assert view["state"] == "draft"
    assert view["production"]["revision"] == 1 and view["production"]["version"] == "1.0.0"
    assert agent.proposed["version"] == "1.1.0"

    v = agent.validate()
    assert v["ok"] and agent.state == "validated"
    s = agent.stage(eng)
    assert s["ok"] and agent.state == "staged"
    p = agent.promote(eng)
    assert p["ok"] and p["revision"] == 2 and p["version"] == "1.1.0"
    assert agent.state == "production"
    assert agent.active()["revision"] == 2

    r = agent.rollback()
    assert r["ok"] and r["active"]["revision"] == 1 and r["active"]["version"] == "1.0.0"
    assert agent.state == "production"
    assert not agent.rollback()["ok"]


def test_gates_run_in_order():
    agent = AgentLifecycle()
    eng = engine()
    assert not agent.stage(eng)["ok"]
    assert not agent.promote(eng)["ok"]
    assert agent.validate()["ok"]
    assert not agent.promote(eng)["ok"]
    assert agent.stage(eng)["ok"]
    assert agent.promote(eng)["ok"]


def test_same_version_cannot_be_promoted_twice():
    agent = AgentLifecycle()
    eng = engine()
    agent.validate()
    agent.stage(eng)
    assert agent.promote(eng)["ok"]
    assert agent.validate()["ok"]
    assert agent.stage(eng)["ok"]
    again = agent.promote(eng)
    assert not again["ok"] and "already the active production revision" in again["error"]


def test_broken_candidate_is_stopped_at_validation():
    agent = AgentLifecycle()
    agent.load_broken()
    v = agent.validate()
    assert not v["ok"] and agent.state == "draft"
    assert "rejected" in v["events"][0]["detail"]
    st = agent.stage(engine())
    assert not st["ok"] and "validate" in st["error"]
    assert agent.active()["revision"] == 1


def test_production_request_uses_active_config_and_records_metrics():
    metrics = Metrics()
    eng = SyncLetterEngine(metrics)
    agent = AgentLifecycle()
    d = parse_claim_response(sample_response("approved"))["decision"]
    before = agent.production_request(eng, d)
    assert before["ok"] and before["revision"] == 1 and before["version"] == "1.0.0"
    assert metrics.requests[-1]["path"] != "model"
    agent.validate()
    agent.stage(eng)
    agent.promote(eng)
    after = agent.production_request(eng, d)
    assert after["ok"] and after["revision"] == 2 and after["version"] == "1.1.0"
    assert any(e["step"] == "request" for e in agent.events)
