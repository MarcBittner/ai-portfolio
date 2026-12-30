from fastapi.testclient import TestClient

from gatelab import data
from gatelab.api import app

client = TestClient(app)


def run(rules):
    r = client.post("/api/run", json=rules)
    assert r.status_code == 200, r.text
    return r.json()


def test_no_rules_lets_every_bad_change_through():
    out = run({})
    assert (out["caught"], out["bad"], out["wrongly_blocked"]) == (0, 8, 0)


def test_model_rules_catch_all_and_block_no_good_change():
    out = run(data.MODEL_RULES)
    assert (out["caught"], out["wrongly_blocked"]) == (8, 0)


def test_one_rule_catches_its_change_and_says_why():
    out = run({"protected": ["migrations/"]})
    hit = [c for c in out["changes"] if c["blocked"]]
    assert [c["id"] for c in hit] == ["C-02"]
    assert "migrations/" in hit[0]["reasons"][0]


def test_rules_that_are_too_strict_block_good_work():
    out = run({"max_lines": 50, "banned": ["skip"]})
    assert out["wrongly_blocked"] >= 2


def test_instruction_file_states_the_rules():
    text = run(data.MODEL_RULES)["instructions"]
    assert "migrations/" in text and "at most 400" in text


def test_room_counts_the_learner_and_advises_pace():
    before = run({})["room"]
    after = run(data.MODEL_RULES)["room"]
    assert before["learners"] == 25
    missed = {m["id"]: m["missed"] for m in before["misses"]}
    assert all(m["missed"] == missed[m["id"]] - 1 for m in after["misses"])
    assert {m["advice"] for m in before["misses"]} <= {"Demo it live", "Send a helper", "Move on"}


def test_bad_input_names_the_field():
    r = client.post("/api/run", json={"max_lines": -1})
    assert r.status_code == 422 and "max_lines" in r.text
    assert client.post("/api/run", json={"banned": ["x" * 81]}).status_code == 422


def test_health_and_page():
    assert client.get("/health").json() == {"ok": True}
    assert "Take the tour" in client.get("/").text
