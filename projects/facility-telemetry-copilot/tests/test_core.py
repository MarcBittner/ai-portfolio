import pytest

from ftc import actions, detect
from ftc.agent import investigate
from ftc.evaluate import QUESTIONS, run
from ftc.evidence import resolve
from ftc.generate import SCENARIOS, build
from ftc.retrieve import search


def test_detect_shapes():
    flat = [10.0 + (i % 3) * 0.01 for i in range(120)]
    assert detect.analyze(flat)["shape"] == "normal"
    step = flat[:70] + [x + 5 for x in flat[70:]]
    assert detect.analyze(step)["shape"] == "step"
    assert detect.analyze(step)["onset"] == 70
    drift = [x + max(0, i - 45) * 0.1 for i, x in enumerate(flat)]
    assert detect.analyze(drift)["shape"] == "drift"
    spike = list(flat)
    spike[100] = 50
    r = detect.analyze(spike)
    assert r["shape"] == "spike" and r["onset"] == 100


@pytest.mark.parametrize("scenario", list(SCENARIOS))
def test_seed_zero_finds_the_seeded_cause(scenario):
    inc = build(scenario, 0)
    res = investigate(inc)
    assert res["conclusion"]["cause"] == SCENARIOS[scenario][1]
    assert res["conclusion"]["confidence"] == "high"
    assert res["conclusion"]["evidence"]


def test_generation_is_deterministic():
    assert build("cdu-setpoint", 3) == build("cdu-setpoint", 3)
    assert build("cdu-setpoint", 3) != build("cdu-setpoint", 4)


@pytest.mark.parametrize("scenario", ["gen-loadbank", "rack-sensor-spike"])
def test_false_alarms_get_no_action(scenario):
    rec = investigate(build(scenario, 0))["recommendation"]
    assert rec["no_action"] and not any(a["mutating"] for a in rec["actions"])


def test_planned_test_over_runbook_range_is_not_waved_through():
    inc = build("gen-loadbank", 0)
    s = inc["tags"]["GEN-1.exhaust_c"]["series"]
    inc["tags"]["GEN-1.exhaust_c"]["series"] = [v + 30 if i > 90 else v for i, v in enumerate(s)]
    assert investigate(inc)["conclusion"]["cause"] != "planned_test"


def test_config_change_on_other_equipment_does_not_trigger_setpoint_hypothesis():
    inc = build("cdu-setpoint", 0)
    for e in inc["events"]:
        if e["eq"] == "CDU-3":
            e["eq"] = "CRAH-6"
    assert investigate(inc)["conclusion"]["cause"] == "inconclusive"


def test_every_evidence_id_resolves():
    for sc in SCENARIOS:
        inc = build(sc, 0)
        res = investigate(inc)
        for e in res["conclusion"]["evidence"]:
            assert resolve(inc, e)["id"] == e
    with pytest.raises(KeyError):
        resolve(build("cdu-setpoint", 0), "ev:999")
    with pytest.raises(KeyError):
        resolve(build("cdu-setpoint", 0), "ts:nope.tag:0-5")


def test_approval_gate_and_audit_chain():
    rec = investigate(build("cdu-setpoint", 0))["recommendation"]
    act = next(a for a in rec["actions"] if a["mutating"])
    sid = "t1"
    actions.propose(sid, rec, act["id"])
    with pytest.raises(actions.NotApproved):
        actions.execute(sid, act["id"])
    assert actions.decide(sid, act["id"], True)["status"] == "executed (simulated)"
    st = actions.state(sid)
    assert st["chain_ok"] and [e["event"] for e in st["audit"]][:2] == ["proposed", "execute refused: not approved"]
    st["audit"][0]["by"] = "someone"
    assert not actions.verify_chain(st["audit"])


def test_rejected_action_never_runs():
    rec = investigate(build("chiller-fouling", 0))["recommendation"]
    act = next(a for a in rec["actions"] if a["mutating"])
    actions.propose("t2", rec, act["id"])
    assert actions.decide("t2", act["id"], False)["status"] == "rejected"
    with pytest.raises(actions.NotApproved):
        actions.execute("t2", act["id"])


def test_readonly_step_cannot_be_proposed():
    rec = investigate(build("cdu-setpoint", 0))["recommendation"]
    ro = next(a for a in rec["actions"] if not a["mutating"])
    with pytest.raises(actions.UnknownAction):
        actions.propose("t3", rec, ro["id"])


def test_retrieval_hits_expected_section():
    for q, exp in QUESTIONS:
        assert search(q, 1)[0]["id"] == exp


def test_eval_gate_passes_offline():
    r = run()
    assert r["pass"], r["gate"]
    assert r["cases"] == 48
