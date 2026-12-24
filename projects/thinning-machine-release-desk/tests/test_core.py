import math

from fastapi.testclient import TestClient

from thinrelease import brief, fleet, plan, vision
from thinrelease.api import app

client = TestClient(app)


def test_fit_recovers_an_exact_circle():
    pts = [(3 + 8 * math.cos(a / 10), 200 + 8 * math.sin(a / 10)) for a in range(20, 45)]
    assert vision.fit_circle(pts)[2] == __import__("pytest").approx(8, abs=1e-6)


def test_gate_ships_the_robust_release_and_holds_the_others():
    assert fleet.release_check("3.1")["ships"]
    assert not fleet.release_check("3.0")["ships"]
    assert not fleet.release_check("3.2")["ships"]


def test_held_release_reaches_no_machine():
    assert fleet.rollout("3.2")["waves"] == []


def test_rollout_skips_machines_with_a_fault():
    r = fleet.rollout("3.1")
    assert {b["id"] for b in r["blocked"]} == {"HV-04", "HV-06"}
    assert sorted(m for w in r["waves"] for m in w["machines"]) == ["FB-01", "FB-02", "FB-03", "FB-05", "FB-07", "FB-08"]


def test_holding_time_for_long_term_work_trades_against_commitments():
    none, default = plan.schedule({}, 0), plan.schedule({}, 30)
    assert none["late_commitments"] == 0 and none["late_investments"] > 0
    assert default["late_commitments"] > 0


def test_hires_pull_finish_weeks_in():
    def total(p):
        return sum(i["late_weeks"] for i in p["items"])

    assert total(plan.schedule({"data": 2, "embedded": 2, "vision": 2}, 30)) < total(plan.schedule({}, 30))


LINES = ["Release 3.1: Passes.", "Machine fault on HV-04: check the link.", "Commitments late: 2."]
SEASON = {"late_commitments": 2, "invest_pct": 30}


def test_ask_with_an_invented_number_is_replaced():
    out = brief.write(LINES, "3.1", True, SEASON, chat=lambda *_: ("Approve 3.1. 7 commitments are late.", "m"))
    assert out["source"].startswith("Built from the facts")
    assert "7" in out["checked"]


def test_checked_ask_is_kept():
    out = brief.write(LINES, "3.1", True, SEASON, chat=lambda *_: ("Approve the rollout of 3.1.", "m"))
    assert out["source"] == "m"


def test_ask_cannot_clear_a_held_release_or_misname_a_fault():
    assert brief.problem("Ship release 3.2 now.", LINES, "3.2", False)
    assert "machine" in brief.problem("Fix ZZ-99.", LINES, "3.1", True)
    assert "commitment" in brief.problem("HV-04 is a late commitment.", LINES, "3.1", True)


def test_endpoints():
    assert client.get("/health").json() == {"ok": True}
    assert client.get("/").status_code == 200
    assert client.get("/api/stem", params={"machine": "nope"}).status_code == 404
    assert len(client.get("/api/field").json()["machines"]) == 8
    assert client.post("/api/brief", json={"release": "3.1"}).json()["ask"]
