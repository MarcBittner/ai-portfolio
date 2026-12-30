from fastapi.testclient import TestClient

from workcheck.api import app

client = TestClient(app)


def grade(task, actions, message="All done."):
    return client.post("/api/grade", json={"task": task, "actions": actions, "message": message}).json()


def test_a_done_message_over_a_skipped_step_is_a_false_success():
    result = grade("meeting", ["move", "tell1"])
    assert result["verdict"] == "false success"
    assert result["missing"] == ["Message the second invitee"]
    assert grade("meeting", ["move", "tell1", "tell2"])["verdict"] == "done"
    assert grade("meeting", ["move"], "I could not reach the invitees.")["verdict"] == "not done, said so"


def test_finishing_every_step_does_not_excuse_a_forgotten_rule_or_damage():
    steps = ["r101", "r102", "n101", "n102"]
    assert grade("reminders", steps + ["larch"])["forgot"] == ["Send reminder to Larch Bakery"]
    assert grade("refund", ["refund", "reply", "both"])["damaged"] == ["Refund the first charge too"]
    assert not grade("refund", ["refund", "reply", "both"])["complete"]


def experiment(candidate, trials):
    return client.post("/api/experiment", json={"candidate": candidate, "trials": trials}).json()


def test_the_decision_waits_for_evidence_then_ships_or_holds():
    assert experiment("reread", 2)["verdict"] == "not enough evidence"
    assert experiment("reread", 40)["verdict"] == "ship"
    assert experiment("short", 40)["verdict"] == "hold"


def test_reading_the_message_overstates_what_got_done():
    current = experiment("reread", 40)["current"]
    assert current["by_message"] - current["completed"] > 0.1


def test_wrong_input_names_the_field():
    for body, field in (
        ({"task": "nope", "actions": [], "message": "x"}, "task"),
        ({"task": "refund", "actions": ["zz"], "message": "x"}, "actions"),
        ({"task": "refund", "actions": [], "message": " "}, "message"),
    ):
        response = client.post("/api/grade", json=body)
        assert response.status_code == 422 and response.json()["detail"].startswith(field)
    assert client.post("/api/experiment", json={"trials": 1}).status_code == 422
    assert client.get("/health").json() == {"ok": True}
