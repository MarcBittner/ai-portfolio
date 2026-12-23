from datetime import date

import pytest
from fastapi.testclient import TestClient

from readiness import billing, quality
from readiness.api import app

client = TestClient(app)
EXCEPTION = {"obligation": "peak", "owner": "Priya", "approver": "Sam", "follow_up": "2026-11-16",
             "reason": "Load test not built; on-call watches the portal"}


def post(**release):
    return client.post("/api/readiness", json=release)


def statuses(body):
    return {o["id"]: o["status"] for o in body["obligations"]}


def test_health_and_page():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Tax release readiness desk" in client.get("/").text


def test_candidate_is_held_on_the_defects_it_carries():
    body = post().json()
    assert body["decision"] == "Hold"
    assert statuses(body) == {"bills": "met", "discounts": "failed", "posting": "failed", "liens": "no test",
                              "assistant": "failed", "peak": "no test"}


def test_last_day_of_discount_window():
    parcel = billing.PARCELS["04-118-220"]
    day = date(2026, 11, 30)
    assert billing.amount_due(parcel, day, billing.CANDIDATE) != billing.amount_due(parcel, day, billing.FIXED)


def test_full_path_to_go_with_exception():
    body = post(build="2026.11.1", added=["liens"], exceptions=[EXCEPTION]).json()
    assert body["decision"] == "Go with exception"
    assert body["blockers"] == []
    assert body["measures"]["open_actions"] == 0


@pytest.mark.parametrize(
    "change,message",
    [
        ({"approver": "priya "}, "other than the owner"),
        ({"obligation": "liens"}, "cannot be excepted"),
        ({"obligation": "bills"}, "already met"),
        ({"reason": "later"}, "at least 15"),
        ({"follow_up": "2026-11-01"}, "after the release date"),
    ],
)
def test_exceptions_are_refused(change, message):
    res = post(build="2026.11.1", exceptions=[EXCEPTION | change])
    assert res.status_code == 422
    assert message in res.json()["detail"]


def test_assistant_grader_catches_wrong_amount():
    case = quality.CHECKS["assistant"](billing.FIXED)
    assert all(c["ok"] for c in case)
    from readiness.checks import grade_reply

    assert grade_reply("You owe $1.00.", "2.00", date(2027, 3, 31)) != "$2.00"
