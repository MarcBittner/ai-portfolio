import hashlib
import hmac
import json

from conftest import request


def row(state, field):
    return next(r for r in state["job"]["rows"] if r["field"] == field)


def kinds(state):
    return [line["kind"] for line in state["log"]]


def test_first_visit_has_thirty_matching_pairs_and_an_empty_log(visitor):
    state = visitor.state()
    assert len(state["jobs"]) == 30
    assert state["job"]["same"] is True
    assert state["log"] == []


def test_lost_message_leaves_a_difference_until_both_sides_are_compared(visitor):
    state = visitor.change("lost")
    assert state["job"]["same"] is False
    assert state["log"] == []
    assert row(state, "priority")["tracker"] == "urgent" != row(state, "priority")["old"]

    state = visitor.compare()
    assert state["job"]["same"] is True
    assert row(state, "priority")["old"] == "urgent"
    assert state["compare"] == {"tracker": 30, "old": 30, "pairs": 30, "differed": 1, "repaired": 1, "waiting": 0}
    assert "repaired" in kinds(state)
    assert "own" in kinds(state), "the repair's own message came back and was not sent on"


def test_compare_with_nothing_wrong_repairs_nothing(visitor):
    assert visitor.compare()["compare"]["differed"] == 0


def test_message_twice_does_its_work_once(visitor):
    state = visitor.change("twice")
    assert state["job"]["same"] is True
    assert kinds(state).count("applied") == 1
    assert kinds(state).count("duplicate") == 1


def test_a_merge_of_both_sides_names_both_authors(visitor):
    state = visitor.change("both_other")
    merged = next(line for line in state["log"] if line["kind"] == "applied")
    assert "a team member in the new tracker" in merged["by"]
    assert "a clerk in the old system" in merged["by"]


def test_older_message_after_a_newer_one_changes_nothing(visitor):
    state = visitor.change("order")
    assert state["job"]["same"] is True
    assert row(state, "priority")["old"] == "urgent"
    assert kinds(state).count("applied") == 1
    assert "stale" in kinds(state)


def test_our_own_write_does_not_come_back_as_a_change(visitor):
    state = visitor.change("twice")
    assert kinds(state).count("own") == 1
    assert kinds(state).count("applied") == 1


def test_both_changed_different_fields_are_merged(visitor):
    state = visitor.change("both_other")
    assert state["job"]["same"] is True and state["job"]["waiting"] == []
    assert row(state, "priority")["old"] == "urgent"
    assert row(state, "status")["tracker"] == row(state, "status")["old"]


def test_both_changed_same_field_waits_for_a_person(visitor):
    state = visitor.change("both_same")
    assert state["job"]["same"] is False
    [held] = state["job"]["waiting"]
    assert held["field"] == "priority" and held["tracker"] == "urgent" and held["old"] != "urgent"

    state = visitor.compare()
    assert state["compare"]["waiting"] == 1 and state["compare"]["repaired"] == 0

    state = visitor.call("/api/decide", {"job": "OT-101", "field": "priority", "keep": "old",
                                         "tracker": held["tracker"], "old": held["old"]})
    assert state["job"]["same"] is True and state["job"]["waiting"] == []
    assert row(state, "priority")["tracker"] == held["old"]
    assert "decided" in kinds(state)


def test_a_decision_on_values_that_have_moved_is_refused(visitor):
    [held] = visitor.change("both_same")["job"]["waiting"]
    visitor.change("lost", value="medium" if held["old"] != "medium" else "high")
    answer = visitor.call("/api/decide", {"job": "OT-101", "field": "priority", "keep": "tracker",
                                          "tracker": held["tracker"], "old": held["old"]}, expect=409)
    assert "changed" in answer["error"]


def test_title_and_date_travel_in_the_old_systems_format(visitor):
    visitor.change("lost", field="due", value="2027-03-05")
    state = visitor.compare()
    assert row(state, "due")["old"] == "2027-03-05" and row(state, "due")["old_raw"] == "05.03.2027"


def sign(secret, body):
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def test_signature_is_checked_over_the_raw_bytes_before_anything_else(server, visitor):
    visitor.state()
    secret = server.connector.secret(visitor.id, "tracker")
    assert secret.startswith("plane_wh_")
    body = json.dumps({"event": "workitem.updated"}).encode()
    url = f"{server.url}/hooks/tracker/{visitor.id}"
    for signature in ("", "0" * 64, sign(secret, body + b" "), sign("plane_wh_wrong", body)):
        status, _ = request(url, "POST", body, {"X-Plane-Signature": signature})
        assert status == 401
    assert kinds(visitor.state()) == ["rejected"] * 4


def test_a_side_that_is_down_answers_503_and_nothing_is_marked_done(server, visitor):
    visitor.state()
    server.oldsystem.down.add(visitor.id)
    state = visitor.change("twice")
    assert "failed" in kinds(state)
    assert state["job"]["same"] is None
    server.oldsystem.down.discard(visitor.id)
    state = visitor.compare()
    assert state["job"]["same"] is True
