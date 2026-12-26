import copy

import pytest
from fastapi.testclient import TestClient

from signoff.main import app
from signoff.sample import RULES, SETTINGS

client = TestClient(app)


@pytest.fixture
def body():
    return {"settings": dict(SETTINGS), "rules": copy.deepcopy(RULES)}


def advice(out):
    return {r["id"]: r["advice"]["action"] for r in out["rules"]}


def test_monday_morning_from_the_first_screen_to_a_signed_rule(body):
    out = client.post("/api/assess", json=body).json()
    solver = out["rules"][0]
    assert (solver["proof"]["right"], solver["proof"]["wrong"], solver["proof"]["overturned"]) == (36, 11, 7)
    assert advice(out)["solver"] == "fix" and advice(out)["vpn"] == "stop"
    assert {"bonus", "oneway"} <= set(out["plan"]["ids"])

    no = client.post("/api/sign-off", json={**body, "rule_id": "solver", "level": "hold"})
    assert no.status_code == 409 and no.json()["kind"] == "proof"

    tight = client.post("/api/tighten", json={**body, "rule_id": "solver"}).json()
    body["rules"][0]["draft"] = tight["conditions"]
    out = client.post("/api/assess", json=body).json()
    assert (out["rules"][0]["proof"]["right"], out["rules"][0]["proof"]["wrong"]) == (32, 0)
    assert out["rules"][0]["proven"] == "hold"
    assert advice(out)["solver"] == "release" and advice(out)["bonus"] == "wait"

    full = client.post("/api/sign-off", json={**body, "rule_id": "solver", "level": "hold"})
    assert full.status_code == 409 and full.json()["kind"] == "hours"
    assert full.json()["offers"][0]["id"] == "vpn"
    assert "need 104 case hours a week, and your team has 100" in full.json()["message"]

    body["rules"][-1]["running"] = None
    done = client.post("/api/sign-off", json={**body, "rule_id": "solver", "level": "hold"})
    assert done.status_code == 200 and "Freeze withdrawals" in done.json()["note"]
    body["rules"][0]["running"] = done.json()["running"]
    assert advice(client.post("/api/assess", json=body).json())["solver"] == "keep"


def test_fewer_analysts_change_the_advice(body):
    body["settings"]["analysts"] = 2
    out = client.post("/api/assess", json=body).json()
    assert out["now"]["hours"] > out["capacity"]
    # 50 hours: even think time (22.5) with same device (20) keeps the most, and leaves no room for 10.5 more.
    assert (advice(out)["timing"], advice(out)["device"], advice(out)["takeover"]) == ("release", "keep", "stop")


def test_the_sample_file_can_be_sent_back_and_gives_the_same_answer(body):
    got = client.get("/api/sample-file")
    assert got.headers["cache-control"] == "private, no-store"
    own = client.post("/api/assess", json={**body, "csv": got.text}).json()
    assert own == client.post("/api/assess", json=body).json()


def test_bad_input_gets_a_plain_message(body):
    file = client.post("/api/assess", json={**body, "csv": "account,week\nA,x"})
    assert file.status_code == 422 and "line 2" in file.json()["message"] and file.json()["file"]
    body["settings"]["review_bar"] = 95
    assert "cannot be higher" in client.post("/api/assess", json=body).json()["message"]
    body["rules"][0]["draft"][0]["signal"] = "1; DROP TABLE accounts"
    assert client.post("/api/assess", json=body).status_code == 422
    assert client.post("/api/assess", content=b"x" * 1_000_001).status_code == 413


def test_a_rule_without_conditions_is_blocked_not_run(body):
    body["rules"][0]["draft"] = []
    out = client.post("/api/assess", json=body).json()["rules"][0]
    assert out["advice"]["action"] == "blocked" and out["proof"] is None
    assert client.post("/api/sign-off", json={**body, "rule_id": "solver", "level": "review"}).status_code == 409


def test_a_large_file_sends_back_only_the_accounts_the_page_lists(body):
    rows = [f"P-{i},{1 + i % 2},5,{'confirmed' if i % 4 < 2 else 'cleared'}" for i in range(4000)]
    body["csv"] = "account,week,vpn_logins,verdict\n" + "\n".join(rows)
    proof = client.post("/api/assess", json=body).json()["rules"][-1]["proof"]
    # Half of the 4,000 are in the judging week. Of those, half are confirmed.
    assert (proof["right"], proof["wrong"], proof["unchecked"]) == (1000, 1000, 0)
    assert [a["result"] for a in proof["accounts"]].count("cheat") == 50
    assert len(proof["accounts"]) == 100
