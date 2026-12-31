from fastapi.testclient import TestClient

from alertdesk.api import app

client = TestClient(app)


def post(path, body):
    res = client.post(path, json=body)
    assert res.status_code == 200
    return res.json()


def diagnosis(alert):
    return client.get(f"/api/alerts/{alert}/diagnosis").json()


def test_each_alert_gets_its_cause_and_severity():
    got = {a: (diagnosis(a)["cause"], diagnosis(a)["severity"]) for a in ("A-101", "A-102", "A-103", "A-104", "A-105")}
    assert got == {"A-101": ("release", "SEV1"), "A-102": ("memory", "SEV2"), "A-103": ("database", "SEV2"), "A-104": ("image", "SEV3"), "A-105": ("noise", "SEV3")}


def test_only_the_right_action_fixes_it():
    for alert in ("A-101", "A-102", "A-103", "A-104", "A-105"):
        best = diagnosis(alert)["suggested"]
        fixed = [a for a in ("rollback", "restart", "scale", "memory", "escalate", "tune") if post(f"/api/alerts/{alert}/act", {"action": a})["result"] == "fixed"]
        assert fixed == [best]
    assert post("/api/alerts/A-103/act", {"action": "scale"})["result"] == "harm"


def test_no_card_number_or_member_id_reaches_the_page():
    text = client.get("/api/start").text + client.get("/api/alerts/A-101/diagnosis").text
    assert "4111" not in text and "MBR-" not in text and "[card number]" in text


def test_update_refused_with_a_gap_or_a_card_number():
    out = post("/api/alerts/A-101/update", {"impact": "Card 4111-1111-1111-1111 declined", "done": "Rolled back", "next_update": ""})
    assert out["ready"] is False and out["update"] == ""
    assert out["missing"] == ["time of the next update"] and out["remove"] == ["[card number]"]


def test_update_and_review_list_what_was_tried():
    out = post("/api/alerts/A-101/update", {"impact": "Some payments failed", "done": "Rolled back", "next_update": "02:45", "actions": ["restart", "rollback"]})
    assert out["ready"] is True and out["update"].startswith("[SEV1] Card authorisation errors")
    assert "Restart the pods: does not help" in out["review"] and "Roll back the release: fixed" in out["review"]


def test_replay_of_the_week():
    noisy = post("/api/replay", {"threshold": 80, "readings": 1})
    assert (noisy["pages"], noisy["false"], noisy["missed"]) == (8, 6, 0)
    calm = post("/api/replay", {"threshold": 80, "readings": 6})
    assert (calm["pages"], calm["false"], calm["missed"]) == (2, 0, 0)
    assert post("/api/replay", {"threshold": 98, "readings": 6})["missed"] == 2


def test_unknown_alert_and_bad_input():
    assert client.get("/api/alerts/nope/diagnosis").status_code == 404
    assert client.post("/api/replay", json={"threshold": 0, "readings": 1}).status_code == 422
