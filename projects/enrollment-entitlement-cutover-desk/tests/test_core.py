import pytest
from fastapi.testclient import TestClient

from eecd import estate, evaluation, narrate, parity, plan, rules
from eecd.api import app

client = TestClient(app)


def _rows():
    return {(r["student"], r["item"]): r for r in parity.compare()["rows"]}


def test_extension_and_bundle_rules():
    e = rules.expected(estate.ORDERS)
    assert e[("s03", "course:510")]["expires"] == "2026-06-04"
    assert e[("s02", "attempt:cert")]["attempts"] == 1 and ("s02", "course:510") in e
    assert ("s04", "course:510") not in e
    assert ("s07", "course:510") in e and ("s06", "course:510") not in e


def test_live_estate_verdicts():
    rows = _rows()
    got = {k: (r["status"], r["cause"]) for k, r in rows.items() if r["status"] != "match"}
    assert got == {
        ("s03", "course:510"): ("migration", "C1"), ("s04", "course:510"): ("legacy", "C5"),
        ("s06", "course:510"): ("legacy", "C6"), ("s07", "course:510"): ("legacy", "C6"),
        ("s08", "attempt:cert"): ("migration", "C2"), ("s09", "course:510"): ("migration", "C4"),
        ("s10", "course:510"): ("migration", "C3"), ("s11", "course:510"): ("benign", "C7")}


def test_parity_counts():
    r = parity.compare()
    assert r["total"] == 61 and r["counts"]["migration"] == 4 and r["counts"]["legacy"] == 3
    assert r["parity"] == pytest.approx(54 / 61, abs=1e-3)


def test_plan_blocks_on_open_defects_and_respects_freeze():
    p = plan.plan(parity.compare(), engineers=6, freeze_start=4, freeze_end=7)
    by = {w["id"]: w for w in p["waves"]}
    assert by["ident"]["status"] == "blocked" and by["admin"]["status"] == "waiting"
    assert by["retire"]["status"] == "signoff"
    assert all(not (4 <= w["cutover_week"] <= 7) for w in p["waves"])
    assert by["orders"]["held_for_freeze"]
    assert p["first_blocked"] == "ident"


def test_plan_ready_when_no_defects_and_more_engineers_finish_sooner():
    clean = {"open_causes": {}}
    p = plan.plan(clean, 6, 99, 99)
    assert {w["status"] for w in p["waves"]} == {"ready"}
    assert plan.plan(clean, 2, 99, 99)["finish_week"] > plan.plan(clean, 8, 99, 99)["finish_week"]


def test_plan_dependency_order():
    ids = [w["id"] for w in plan.plan({"open_causes": {}})["waves"]]
    for k, c in plan.COMPONENTS.items():
        assert all(ids.index(d) < ids.index(k) for d in c["deps"])


def test_narration_verifier():
    rep = parity.compare()
    facts = narrate.facts_for(rep, plan.plan(rep))
    assert narrate.verify("Wave 1 is blocked by 1 defect; parity is 88.5 percent.", facts)[0]
    assert not narrate.verify("Wave 1 is blocked and 99 records fail.", facts)[0]
    assert not narrate.verify("Student s99 is blocked.", facts)[0]
    assert not narrate.verify("Things look fine.", facts)[0]


def test_eval_gate_and_naive_baseline():
    r = evaluation.evaluate()
    assert r["gate"]["pass"] and all(c["ok"] for c in r["cases"])
    assert r["naive"]["precision"] < 0.5


def test_api_roundtrip():
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/api/parity").json()["counts"]["migration"] == 4
    assert client.get("/api/student/s03").json()["records"][0]["cause"] == "C1"
    assert client.get("/api/student/zz").status_code == 404
    assert client.get("/api/plan?engineers=3").json()["engineers"] == 3
    assert client.get("/").status_code == 200
