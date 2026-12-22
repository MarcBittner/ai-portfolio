import pytest
from fastapi.testclient import TestClient

from nocdesk import desk, rules
from nocdesk.api import app


def test_queue_is_worst_first_and_healthy_jobs_have_no_ticket():
    board = desk.board(desk.new_state())
    assert board["jobs_checked"] == 8 and board["healthy"] == 2
    assert [t["priority"] for t in board["tickets"]] == ["P1", "P1", "P1", "P2", "P2", "P3"]
    assert board["past_rpo"] == 4


def test_rpo_boundary_is_not_a_breach():
    assert not rules.rpo_breached({"last_good_hours": 24, "rpo_hours": 24})
    assert rules.rpo_breached({"last_good_hours": 25, "rpo_hours": 24})


def test_close_is_refused_until_checks_escalation_and_update_are_done():
    state = desk.new_state()
    with pytest.raises(desk.Refused) as e:
        desk.act(state, "j1", "resolve", note="Fixed")
    for need in ("first check", "senior engineer", "customer update"):
        assert need in str(e.value)
    desk.act(state, "j1", "escalate", note="Writer is failed.", checks=[0])
    desk.act(state, "j1", "send_update")
    done = desk.act(state, "j1", "resolve", note="Service restarted, job succeeded.", checks=[0, 1, 2])
    assert done["state"] == "resolved"
    with pytest.raises(desk.Refused):
        desk.act(state, "j1", "note", note="a", next_step="b")


def test_escalation_needs_a_note_and_a_check():
    state = desk.new_state()
    with pytest.raises(desk.Refused):
        desk.act(state, "j3", "escalate", checks=[0])
    with pytest.raises(desk.Refused):
        desk.act(state, "j3", "escalate", note="Full", checks=[])


def test_update_says_when_the_limit_is_passed():
    assert "so we are past it" in desk.ticket(desk.new_state(), "j1")["customer_update"]
    assert "so we are past it" not in desk.ticket(desk.new_state(), "j2")["customer_update"]


def test_each_visitor_has_their_own_queue():
    one, two = TestClient(app), TestClient(app)
    one.get("/api/board")
    two.get("/api/board")
    assert one.post("/api/tickets/j2", json={"action": "note", "note": "Read log.", "next_step": "Wait."}).is_success
    assert "Read log." in one.get("/api/handover").text
    assert "Read log." not in two.get("/api/handover").text
    assert one.post("/api/tickets/j4", json={"action": "note"}).status_code == 409
    assert one.post("/api/tickets/zz", json={"action": "note"}).status_code == 404
    assert one.get("/health").json() == {"ok": True}
