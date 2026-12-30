from fastapi.testclient import TestClient

from drill import coach
from drill.api import app
from drill.scenarios import SCENARIOS

client = TestClient(app)


def good(scenario):
    s = SCENARIOS[scenario]
    return {"scenario": scenario, "checked": [c["id"] for c in s["checks"] if c["key"]], "cause": s["cause"], "action": s["action"],
            "known": f"We saw the {s['terms'][0]} problem.", "change": "Add an alert and a limit."}


def review(body):
    res = client.post("/api/review", json=body)
    assert res.status_code == 200
    return res.json()


def missed(body):
    return [m["habit"] for m in review(body)["marks"] if not m["good"]]


def test_a_good_attempt_shows_all_five_habits_in_every_incident():
    assert [review(good(k))["score"] for k in SCENARIOS] == [5, 5, 5]


def test_a_right_cause_without_evidence_counts_as_a_guess():
    body = good("checkout") | {"checked": ["impact"]}
    assert missed(body) == ["evidence", "cause"]


def test_order_action_and_write_up_are_marked():
    body = good("checkout") | {"checked": ["cpu", "impact", "changes", "database"], "action": "scale", "change": "Be more careful."}
    assert missed(body) == ["impact", "action", "writeup"]


def test_the_answers_are_not_sent_before_the_attempt():
    for s in client.get("/api/start").json().values():
        assert not {"cause", "action", "why_action", "prevention", "terms"} & set(s)


def test_an_attempt_without_a_choice_is_refused():
    assert client.post("/api/review", json=good("disk") | {"cause": ""}).status_code == 422


def test_notes_put_the_most_missed_habit_first():
    text = client.post("/api/plan", json={"attempts": [{"scenario": "disk", "missed": ["writeup", "action"]}, {"scenario": "retry", "missed": ["writeup"]}]}).json()["text"]
    assert text.index("write it up so it does not recur (missed 2 of 2)") < text.index("stop the harm safely (missed 1 of 2)")


def test_burn_rate():
    assert coach.budget(99.9, 4.2) == {"burn": 42.0, "hours_to_empty": 17.1}
