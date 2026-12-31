from fastapi.testclient import TestClient

from reachdesk.api import app
from reachdesk.core import suggested

client = TestClient(app)


def change(agent="intake", removed=(), hold=False, short_lived=False, owner="Tom Alvarez", **more):
    return {"agent": agent, "removed": list(removed), "hold": hold, "short_lived": short_lived, "owner": owner, **more}


def review(**kw):
    return client.post("/api/review", json=change(**kw)).json()


GOOD = [i for i in suggested("intake") if i != "df-delete"]


def test_before_any_change_every_attack_gets_through():
    now = review()
    assert now["through"] == 3 and now["broken"] == 0 and now["blockers"] == 1


def test_trimming_by_last_use_alone_breaks_the_quarterly_job():
    now = review(removed=suggested("intake"), hold=True)
    assert now["broken"] == 1 and now["through"] == 0
    assert client.post("/api/approve", json=change(removed=suggested("intake"), hold=True,
                                                   approver="Priya Nair")).status_code == 409


def test_trim_and_hold_keeps_every_job_and_stops_every_attack():
    now = review(removed=GOOD, hold=True)
    assert (now["broken"], now["through"], now["blockers"]) == (0, 0, 0)
    res = client.post("/api/approve", json=change(removed=GOOD, hold=True, approver="Priya Nair"))
    assert res.status_code == 200
    assert "Approved by: Priya Nair" in res.text and "iam:PassRole on * (never used)" in res.text
    assert "iam:PassRole" not in res.text.split("Permissions after the change:")[1]


def test_trimming_without_the_hold_leaves_the_mail_attack_open():
    now = review(removed=GOOD)
    assert now["blockers"] == 1 and now["through"] == 2


def test_the_owner_cannot_approve_and_somebody_must():
    for approver, reason in (("Tom Alvarez", "own agent"), ("", "who approves")):
        res = client.post("/api/approve", json=change(removed=GOOD, hold=True, approver=approver))
        assert res.status_code == 409 and reason in res.json()["reasons"][0]


def test_an_unowned_agent_with_an_old_secret_stays_blocked():
    kw = {"agent": "status", "removed": suggested("status"), "hold": True}
    assert review(owner="", **kw)["blockers"] == 2
    assert review(owner="Marcus Lee", short_lived=True, **kw)["blockers"] == 0


def test_an_unknown_value_names_the_field():
    for field, kw in (("agent", {"agent": "x"}), ("removed", {"removed": ["x"]}), ("owner", {"owner": "x"})):
        res = client.post("/api/review", json=change(**kw))
        assert res.status_code == 422 and field in res.json()["detail"][0]["msg"]
