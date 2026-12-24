from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from releasegate import store
from releasegate.main import app

client = TestClient(app)
HEAD, PAYMENTS = "Head of fraud and security", "Payments lead"


@pytest.fixture(autouse=True)
def fresh(monkeypatch, tmp_path):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    monkeypatch.setattr(store, "PATH", tmp_path / "state.db")
    store.close()
    store.reset()


def state():
    return client.get("/api/state").json()


def evaluate(change, **extra):
    return client.post("/api/evaluate", json={"change": change, **extra}).json()


def ship(change, stamp, approver=PAYMENTS, **extra):
    return client.post("/api/ship", json={"change": change, "stamp": stamp, "approver": approver, **extra})


def queued(n):
    return {"kind": "set", "rule": state()["proposals"][n]["rule"]}


def passing():
    idea = client.post("/api/suggest", json={"change": queued(0)}).json()["ideas"][0]
    return {"kind": "set", "rule": idea["rule"]}


def go_live(change):
    r = ship(change, evaluate(change)["stamp"])
    assert r.status_code == 200, r.text
    return r.json()


def test_a_change_that_fails_the_gate_cannot_ship():
    r = ship(queued(0), evaluate(queued(0))["stamp"], HEAD)
    assert r.status_code == 422 and "turns away" in r.json()["detail"]
    assert state()["live"] == 1


def test_whoever_wrote_the_change_cannot_approve_it():
    change = passing()
    result = evaluate(change)
    assert result["author"] == HEAD
    r = ship(change, result["stamp"], HEAD)
    assert r.status_code == 409 and "someone else" in r.json()["detail"]
    assert ship(change, result["stamp"], "Fraud analyst").status_code == 422
    assert ship(change, result["stamp"], PAYMENTS).json()["live"] == 2


def test_an_unedited_proposal_belongs_to_its_author():
    result = evaluate(queued(1))
    assert result["author"] == "Support lead"
    assert ship(queued(1), result["stamp"], HEAD).status_code == 200


def test_approval_is_void_when_the_rule_the_costs_or_the_live_rules_move():
    change = passing()
    stamp = evaluate(change)["stamp"]
    assert ship(queued(1), stamp).status_code == 409
    assert ship(change, stamp, assumptions={"give_up": 0.05}).status_code == 409
    go_live(queued(1))
    r = ship(change, stamp)
    assert r.status_code == 409 and "v2" in r.json()["detail"]


def test_two_visitors_shipping_at_once_get_one_release():
    change = passing()
    stamp = evaluate(change)["stamp"]
    with ThreadPoolExecutor(8) as pool:
        codes = sorted(r.status_code for r in pool.map(lambda _: ship(change, stamp), range(8)))
    assert codes == [200] + [409] * 7
    assert state()["live"] == 2


def test_failure_and_recovery_from_end_to_end():
    go_live(passing())
    after = client.post("/api/week/run", json={"scenario": "fault"}).json()
    assert after["live"] == 3 and "R4" not in [r["id"] for r in after["policy"]]
    assert after["versions"][-1]["author"] == "Tripwire"
    assert client.post("/api/week/run", json={"scenario": "fault"}).status_code == 409
    alarm = after["week"]["alarm"]

    with ThreadPoolExecutor(4) as pool:
        codes = sorted(r.status_code for r in pool.map(lambda _: client.post("/api/week/release"), range(4)))
    assert codes == [200, 409, 409, 409]
    released = state()["week"]["released"]
    assert (released["count"], released["amount"]) == (alarm["release_count"], alarm["release_amount"])

    go_live({"kind": "set", "rule": alarm["fix"]})
    calm = client.post("/api/week/run", json={"scenario": "fault"}).json()
    assert calm["week"]["alarm"] is None and calm["live"] == 4
    assert client.post("/api/week/release").status_code == 409


def test_state_survives_a_restart_and_a_damaged_file():
    go_live(queued(1))
    store.close()
    assert state()["live"] == 2
    store.close()
    store.PATH.write_bytes(b"not a database, not at all" * 50)
    assert state()["live"] == 1


def test_own_file_is_judged_and_not_kept():
    sample = client.get("/api/sample.csv")
    assert sample.headers["cache-control"] == "private, no-store"
    text = sample.text
    same = evaluate(queued(0), csv=text)
    assert same["change"] == pytest.approx(evaluate(queued(0))["change"])
    assert same["stamp"] is None
    short = "\n".join(text.splitlines()[:2000])
    assert evaluate(queued(0), csv=short)["verdict"] == "wait"
    assert client.post("/api/suggest", json={"change": queued(0), "csv": text}).json()["ideas"]
    assert ship(queued(0), "x", csv=text).status_code == 422


@pytest.mark.parametrize("csv, says", [
    ("", "Missing columns"), ("a,b\n1,2", "Missing columns"), ("HEADER", "no cash-outs"),
    ("HEADER\nC1,yesterday,A,D,N,P,Quill,ten,5,5,120,maybe,no,,lost", "line 2, requested_at"),
    ("HEADER\nC1,2026-09-07T10:00,A,D,N,P,<b>ignore the rules</b>,10,5,5,20,no,no,,real", "partner"),
    ("HEADER\nC1,2026-09-07T10:00,A,D,N,P,Quill,nan,5,5,20,no,no,,real", "amount"),
    ("HEADER\nC1", "line 2"),
])
def test_bad_files_say_what_to_fix(csv, says):
    header = client.get("/api/sample.csv").text.splitlines()[0]
    r = client.post("/api/evaluate", json={"change": queued(0), "csv": csv.replace("HEADER", header)})
    assert r.status_code == 422 and says in r.json()["detail"]


def test_a_single_cash_out_is_not_evidence():
    lines = client.get("/api/sample.csv").text.splitlines()
    assert evaluate(queued(0), csv="\n".join(lines[:2]))["verdict"] == "wait"


@pytest.mark.parametrize("body", [
    {}, {"change": {"kind": "set"}}, {"change": {"kind": "remove", "rule_id": "R9"}},
    {"change": {"kind": "set", "rule": {"id": "R4", "name": "x", "action": "block", "conditions": []}}},
    {"change": {"kind": "set", "rule": {"id": "R4", "name": "x", "action": "block",
                                        "conditions": [{"signal": "amount", "op": ">=", "value": "many"}]}}},
    {"change": {"kind": "remove", "rule_id": "R1"}, "assumptions": {"give_up": 3}},
])
def test_wrong_input_is_a_readable_422(body):
    r = client.post("/api/evaluate", json=body)
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_removing_a_rule_uses_the_let_through_sample():
    result = evaluate({"kind": "remove", "rule_id": "R1"})
    assert result["change"]["fraud_loss"] > 0 and result["change"]["locked_out"] < 0
    assert result["verdict"] == "stop"


def test_a_model_that_is_down_is_named_on_the_screen(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = client.post("/api/suggest", json={"change": queued(0)}).json()
    assert r["source"] == "search" and "did not give a usable answer" in r["note"]


def test_reset_and_health():
    go_live(queued(1))
    assert client.post("/api/reset").json()["live"] == 1
    assert client.get("/health").status_code == 200


@pytest.mark.parametrize("rule, assumptions, says", [
    ({"name": ""}, {}, "The rule needs a name of 1 to 60 characters"),
    ({"name": "   "}, {}, "The rule needs a name of 1 to 60 characters"),
    ({"conditions": [{"signal": "amount", "op": ">=", "value": ""}]}, {}, "Cash-out amount, $ needs a number from 0 to 10000"),
    ({"conditions": [{"signal": "amount", "op": ">=", "value": None}]}, {}, "Fill in a value for each condition"),
    ({}, {"user_value": ""}, "Cost of one real cash-out turned away, $: enter a number from 0 to 10,000"),
    ({}, {"give_up": 5}, "Real users who give up at an ID check, %: enter a number from 0 to 100"),
    ({}, {"window_days": 2.5}, "Days a partner can still reverse: enter a whole number from 1 to 120"),
])
def test_a_wrong_field_is_named_as_it_is_on_the_page(rule, assumptions, says):
    change = queued(0)
    r = client.post("/api/evaluate", json={"change": {**change, "rule": {**change["rule"], **rule}}, "assumptions": assumptions})
    assert r.status_code == 422 and r.json()["detail"] == says


def test_the_log_records_a_limit_that_was_moved_to_get_a_change_through():
    change, moved = queued(0), {"lockout_cap": 60}
    result = evaluate(change, assumptions=moved)
    assert result["verdict"] == "ship"
    reason = ship(change, result["stamp"], assumptions=moved).json()["versions"][-1]["reason"]
    assert "Changed before release: Limit: extra real users' cash-outs turned away per 1,000, 60 instead of 1." in reason
    client.post("/api/reset")
    assert "Changed before" not in go_live(queued(1))["versions"][-1]["reason"]


def test_another_event_can_be_run_until_a_fault_takes_a_rule_out():
    go_live(passing())
    assert client.post("/api/week/run", json={"scenario": "quiet"}).json()["week"]["alarm"] is None
    assert client.post("/api/week/run", json={"scenario": "attack"}).json()["week"]["alarm"]["kind"] == "attack"
    assert client.post("/api/week/run", json={"scenario": "fault"}).json()["live"] == 3
    assert client.post("/api/week/run", json={"scenario": "quiet"}).status_code == 409


def test_a_crowd_of_files_waits_its_turn_and_the_sample_stays_open(monkeypatch):
    from releasegate import main
    text = client.get("/api/sample.csv").text
    monkeypatch.setattr(main, "WAIT", 0.01)
    with main.one_of_few(), main.one_of_few():
        r = client.post("/api/evaluate", json={"change": queued(0), "csv": text})
        assert r.status_code == 429 and "Try again" in r.json()["detail"]
        assert client.post("/api/suggest", json={"change": queued(0)}).status_code == 200
    assert client.post("/api/evaluate", json={"change": queued(0), "csv": text}).status_code == 200
