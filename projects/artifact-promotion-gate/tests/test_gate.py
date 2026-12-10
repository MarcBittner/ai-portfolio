import json

import pytest
from fastapi.testclient import TestClient

from promotion_gate import gate, vexdraft
from promotion_gate.api import app
from promotion_gate.releases import RELEASES

RELAY = "telemetry-relay"
CRITICAL, HIGH = "SYN-2026-0101", "SYN-2026-0102"
WHY = "The XML path is never called."


def failed(name):
    return {c["id"] for c in gate.Board().evaluate(name)["checks"] if not c["ok"]}


def test_starting_decisions():
    got = {n: gate.Board().evaluate(n)["decision"] for n in RELEASES}
    assert got == {RELAY: "blocked", "route-planner": "promote",
                   "ground-console": "blocked", "sensor-fusion": "blocked"}


def test_integrity_failures():
    assert failed("sensor-fusion") == {"signature", "sbom"}
    assert failed("ground-console") == {"builder", "branch", "source", "license"}


def test_statement_plus_exception_promotes_then_expires():
    b = gate.Board()
    b.accept_vex(RELAY, CRITICAL, "not_affected", "vulnerable_code_not_in_execute_path",
                 WHY, "appsec")
    assert b.evaluate(RELAY)["reasons"] == [HIGH]
    b.request_exception(RELAY, HIGH, "Rate limit the listener.", 30, "developer")
    assert b.evaluate(RELAY)["decision"] == "blocked"
    b.approve_exception(RELAY, HIGH, "appsec")
    assert b.evaluate(RELAY)["decision"] == "promote"
    b.days = 31
    assert b.evaluate(RELAY)["reasons"] == [HIGH]


@pytest.mark.parametrize("call", [
    lambda b: b.accept_vex(RELAY, CRITICAL, "not_affected", "trust me", WHY, "appsec"),
    lambda b: b.accept_vex(RELAY, CRITICAL, "not_affected", "component_not_present", WHY,
                           "developer"),
    lambda b: b.request_exception(RELAY, CRITICAL, "Rate limit the listener.", 15, "developer"),
    lambda b: b.request_exception(RELAY, HIGH, "ok", 10, "developer"),
    lambda b: b.approve_exception(RELAY, HIGH, "appsec"),
    lambda b: b.request_exception(RELAY, "SYN-2026-0103", "Rate limit it all.", 5, "developer"),
])
def test_refusals(call):
    with pytest.raises(gate.Refused):
        call(gate.Board())


def test_requester_cannot_approve():
    b = gate.Board()
    b.request_exception(RELAY, HIGH, "Rate limit the listener.", 30, "appsec")
    with pytest.raises(gate.Refused, match="cannot approve"):
        b.approve_exception(RELAY, HIGH, "appsec")


def test_rules_read_the_sample_notes():
    notes = RELEASES[RELAY]["notes"]
    assert vexdraft.by_rules(notes[CRITICAL])["status"] == "not_affected"
    assert vexdraft.by_rules(notes[HIGH])["status"] == "affected"


def test_model_reply_is_checked_against_the_note():
    note = RELEASES[RELAY]["notes"][CRITICAL]
    good = {"status": "not_affected", "justification": "vulnerable_code_not_in_execute_path",
            "quote": "the XML code path is never called at runtime"}
    assert vexdraft.check(json.dumps(good), note)["status"] == "not_affected"
    for bad in ({**good, "quote": "the parser was removed from the build"},
                {**good, "justification": "looks fine"}, {**good, "status": "safe"}):
        with pytest.raises(ValueError):
            vexdraft.check(json.dumps(bad), note)
    reachable = RELEASES[RELAY]["notes"][HIGH]
    with pytest.raises(ValueError, match="reachable"):
        vexdraft.check(json.dumps({**good, "quote": "so a bad frame can reach it"}), reachable)


def test_api(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = TestClient(app)
    h = {"x-session": "t"}
    assert c.get("/health").json()["status"] == "ok"
    assert "Artifact promotion gate" in c.get("/").text
    d = c.post("/api/vex/draft", json={"release": RELAY, "finding": CRITICAL,
                                       "note": RELEASES[RELAY]["notes"][CRITICAL]}).json()
    assert d["by"] == "rules" and d["status"] == "not_affected"
    r = c.post("/api/exceptions/approve", headers=h,
               json={"release": RELAY, "finding": HIGH, "role": "appsec"})
    assert r.status_code == 409
    record = c.get(f"/api/releases/{RELAY}/record", headers=h).json()
    assert record["statement"]["predicate"]["decision"] == "blocked"
    assert c.get("/api/releases/nope").status_code == 404
    assert c.get("/api/metrics", headers=h).json()["total"] == 4
