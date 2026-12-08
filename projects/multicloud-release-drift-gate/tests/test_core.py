import pytest

from release_gate import audit, drift, gate, scenarios, slo, triage

S = scenarios.build()


def run(key):
    s = S[key]
    found = drift.findings(s["plan"])
    return found, gate.decide(found, slo.assess(s["slo"]), s["restore_age_days"])


def test_captured_terraform_plan():
    found, decision = run("on-prem")
    changed = {(f["path"].split(".")[-1], f["live"], f["code"]) for f in found}
    assert changed == {("replicas", "1", "3"), ("memory", "300Mi", "512Mi"),
                       ("type", "NodePort", "ClusterIP")}
    assert decision["verdict"] == "HOLD" and decision["action"] == "reapply"


def test_metadata_drift_does_not_block():
    found, decision = run("aws-saas")
    assert [f["severity"] for f in found] == ["info"]
    assert decision["verdict"] == "PROMOTE"


def test_open_database_blocks():
    found, _ = run("customer-vpc")
    blocking = {f["class"] for f in found if f["severity"] == "block"}
    assert blocking == {"exposure", "data-protection"}


def test_destroying_a_database_blocks():
    plan = {"resource_changes": [{"address": "aws_db_instance.main", "type": "aws_db_instance",
                                  "change": {"actions": ["delete", "create"]}}]}
    assert drift.findings(plan)[0]["class"] == "data-protection"


@pytest.mark.parametrize("bad", [{}, {"resource_changes": [{"address": "x"}]}, []])
def test_bad_plan_is_refused(bad):
    with pytest.raises(drift.PlanError):
        drift.findings(bad)


def test_burn_rate_needs_both_windows():
    assert slo.assess({"5m": 0.02, "30m": 0.02, "1h": 0.02, "6h": 0.001})["alert"] == "page"
    assert slo.assess({"5m": 0.0, "30m": 0.0, "1h": 0.02, "6h": 0.001})["alert"] == "ok"


def test_stale_restore_alone_holds():
    decision = gate.decide([], slo.assess(scenarios.OK), 91)
    assert decision["action"] == "hold"


FOUND = [{"id": "D1", "address": "a.b.c", "path": "spec.replicas", "live": 1, "code": 3}]
LOGS = ["no healthy upstream"]


def reply(text):
    return lambda *a, **k: (text, "fallback", "small model")


def test_valid_model_answer_is_used():
    out = triage.triage(FOUND, LOGS, chat=reply('{"cause":"D1","logs":["L1"],"why":"one pod"}'))
    assert out["source"] == "model" and out["logs"] == ["L1"]


@pytest.mark.parametrize("text", ['{"cause":"D9","why":"x"}',
                                  '{"cause":"D1","logs":["L7"],"why":"x"}', "sure thing"])
def test_invented_or_malformed_answers_are_rejected(text):
    out = triage.triage(FOUND, LOGS, chat=reply(text))
    assert out["source"] == "rules" and "rejected" in out["label"]


def test_audit_chain_detects_edits():
    log = audit.AuditLog()
    log.append(action="reapply", approved=True)
    log.append(action="promote", approved=False)
    assert audit.verify(log.entries)
    log.entries[0]["approved"] = False
    assert not audit.verify(log.entries)
