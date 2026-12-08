import copy

import pytest

from gfnm import actions, detect, fabric, impact, topology
from gfnm.agent import investigate
from gfnm.evidence import resolve
from gfnm.generate import GUIDED, SCENARIOS, N, build
from gfnm.retrieve import search

CAUSE = {k: v[1] for k, v in SCENARIOS.items()}


def test_generator_is_deterministic_and_shapes_hold():
    a, b = build("optic-degradation", 3), build("optic-degradation", 3)
    assert a["tags"] == b["tags"] and a["events"] == b["events"]
    assert all(len(s["series"]) == N for s in a["tags"].values())
    assert build("optic-degradation", 0)["tags"] != build("optic-degradation", 1)["tags"]


def test_detect_shapes():
    base = [1.0 + 0.01 * (i % 3) for i in range(40)]
    assert detect.analyze(base + [1.0] * 40)["shape"] == "normal"
    assert detect.analyze(base + [1.0] * 20 + [9.0] + [1.0] * 30)["shape"] == "spike"
    assert detect.analyze(base + [5.0] * 40)["shape"] == "step"
    assert detect.analyze(base + [1.0 + 0.1 * i for i in range(40)])["shape"] == "drift"
    f = detect.analyze([0.0] * 50 + [1, 0, 1, 0, 2, 0, 1] + [0.0] * 10, "flaps")
    assert f["shape"] == "flapping" and f["minutes"] == 4 and f["total"] == 5
    assert detect.analyze([0.0] * 50 + [1.0] + [0.0] * 9, "flaps")["shape"] == "burst"


def test_penalty_hand_values():
    assert impact.penalty("crc_ppm", 1.0) == 0.0
    assert impact.penalty("crc_ppm", 102.0) == pytest.approx(0.1)
    assert impact.penalty("crc_ppm", 5000.0) == 0.8
    assert impact.penalty("flaps", 1) == 0.5 and impact.penalty("flaps", 3) == 1.0
    assert impact.penalty("pfc_pps", 50) == 0.0 and impact.penalty("pfc_pps", 800) == pytest.approx(0.5)
    assert impact.penalty("util_pct", 99) == 0.0


def test_lost_gpu_hours_hand_computed_and_straggler_rule():
    job = {"id": "j", "hosts": ["GN-01", "GN-02"], "gpus": 16}
    mk = lambda link, metric, series: {"link": link, "metric": metric, "series": series}  # noqa: E731
    tags = {"a": mk("GN-01~LF-1", "flaps", [0, 1, 1, 0] + [0] * 56),
            "b": mk("LF-1~SP-1", "crc_ppm", [0] * 60)}
    est = impact.estimate(tags, job, 60)
    assert est["lost_gpu_hours"] == pytest.approx(2 * 0.5 * 16 / 60, abs=0.005)
    assert est["by_link"] == {"GN-01~LF-1": 0.27}
    off_path = {"a": mk("GN-07~LF-4", "flaps", [1] * 60)}
    assert impact.estimate(off_path, job, 60)["lost_gpu_hours"] == 0.0
    two = {"a": mk("GN-01~LF-1", "flaps", [1] * 60), "b": mk("GN-02~LF-1", "flaps", [1] * 60)}
    assert impact.estimate(two, job, 60)["lost_gpu_hours"] == pytest.approx(0.5 * 16, abs=0.01)


def test_reconcile_variants():
    d = fabric.declared()
    assert topology.reconcile(d, fabric.observed_from(d), 10) == []
    o = fabric.observed_from(d)
    o["links"][0]["speed_g"] = 200
    assert [x["type"] for x in topology.reconcile(d, o, 10)] == ["speed_mismatch"]
    o = fabric.observed_from(d)
    o["links"].append({"a": "LF-1:Eth1/9", "b": "GN-03:eth1", "speed_g": 400, "oper": "up"})
    assert [x["type"] for x in topology.reconcile(d, o, 10)] == ["unexpected"]
    o = fabric.observed_from(d)
    del o["links"][3]
    assert [x["type"] for x in topology.reconcile(d, o, 10)] == ["missing"]
    o = fabric.observed_from(d)
    o["links"][2]["oper"] = "down"
    assert topology.reconcile(d, o, 10)[0]["type"] == "link_down"
    d2 = copy.deepcopy(d)
    d2["cables"][2]["custom_fields"]["maintenance"] = {"wo": "WO-1", "window": [5, 20]}
    r = topology.reconcile(d2, o, 10)[0]
    assert r["type"] == "expected_down" and r["expected"]
    assert topology.reconcile(d2, o, 30)[0]["type"] == "link_down"
    o = fabric.observed_from(d)
    o["firmware"]["LF-2"] = "9.9.9"
    assert topology.reconcile(d, o, 10)[0]["id"] == "topo:firmware_drift:LF-2"


@pytest.mark.parametrize("sc", list(SCENARIOS))
def test_seed0_cause_and_evidence_resolves(sc):
    inc = build(sc, 0)
    res = investigate(inc)
    assert res["conclusion"]["cause"] == CAUSE[sc]
    ids = set(res["conclusion"]["evidence"])
    for s in res["steps"]:
        ids.update(s["evidence"])
    assert ids and all(resolve(inc, e) for e in ids)
    assert any(e.startswith("rb:") for e in res["conclusion"]["evidence"])


def test_other_causes_are_rejected_for_each_incident():
    for sc in SCENARIOS:
        res = investigate(build(sc, 0))
        assert [h["id"] for h in res["hypotheses"] if h["supported"]] == [CAUSE[sc]]


def test_planned_maintenance_proposes_nothing_and_loses_nothing():
    res = investigate(build("planned-maintenance", 0))
    assert res["recommendation"]["no_action"] and res["impact"]["lost_gpu_hours"] == 0.0
    assert not any(a["mutating"] for a in res["recommendation"]["actions"])


def test_miswire_reconciliation_found_and_verify_changes_misses_it():
    res = investigate(build("miswired-cable", 0))
    moved = [e for e in res["conclusion"]["evidence"] if e.startswith("topo:moved")]
    assert moved
    assert res["changes"] and not res["changes"][0]["regressed"]


def test_firmware_change_verified_as_regressed():
    res = investigate(build("firmware-regression", 0))
    assert res["changes"][0]["regressed"]
    assert any("firmware_drift" in e for e in res["conclusion"]["evidence"])


def test_noise_makes_it_escalate_not_guess():
    wrong = 0
    for sc in SCENARIOS:
        for seed in range(100, 104):
            got = investigate(build(sc, seed, 12.0))["conclusion"]["cause"]
            wrong += got not in (CAUSE[sc], "inconclusive")
    assert wrong == 0


def test_evidence_rejects_bad_ids():
    inc = build("optic-degradation", 0)
    for bad in ("ev:99", "topo:moved:none", "ts:nope.crc:0-5", "imp:other", "zz:1"):
        with pytest.raises(KeyError):
            resolve(inc, bad)


def test_mutating_actions_need_approval_and_chain_verifies():
    rec = investigate(build("firmware-regression", 0))["recommendation"]
    sid = "t-gate"
    act = next(a for a in rec["actions"] if a["kind"] == "rollback_fw")
    actions.propose(sid, rec, act["id"])
    with pytest.raises(actions.NotApproved):
        actions.execute(sid, act["id"])
    assert actions.decide(sid, act["id"], True)["status"] == "executed (simulated)"
    st = actions.state(sid)
    assert st["chain_ok"] and [e["event"] for e in st["audit"]][:2] == ["proposed", "execute refused: not approved"]
    st["audit"][0]["by"] = "someone"
    assert not actions.verify_chain(st["audit"])
    ro = next(a for a in rec["actions"] if not a["mutating"])
    with pytest.raises(actions.UnknownAction):
        actions.propose(sid, rec, ro["id"])


def test_rejected_action_never_executes():
    rec = investigate(build("optic-degradation", 0))["recommendation"]
    act = next(a for a in rec["actions"] if a["kind"] == "drain_link")
    actions.propose("t-rej", rec, act["id"])
    assert actions.decide("t-rej", act["id"], False)["status"] == "rejected"
    with pytest.raises(actions.NotApproved):
        actions.execute("t-rej", act["id"])


def test_runbook_retrieval_and_titles_filled():
    assert search("one uplink saturated while the other uplink is idle", 1)[0]["id"] == "FAB-ECMP/4.1"
    res = investigate(build("miswired-cable", 0))
    titles = " ".join(a["title"] for a in res["recommendation"]["actions"])
    assert "{" not in titles and "GN-06" in titles and "LF-4:Eth1/3" in titles


def test_guided_incidents_exist():
    assert set(GUIDED) <= set(SCENARIOS)
