import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import ROOM

from filerdesk.desk import Problem

WHY = "The register shows the same company."


def token(desk, number):
    return desk.detail(ROOM, number, True)["token"]


def test_the_samples_start_where_the_screen_says(desk):
    assert {a["number"]: a["status"] for a in desk.queue(ROOM)} == {
        "FA-1001": "READY",
        "FA-1002": "READY",
        "FA-1003": "REVIEW",
        "FA-1004": "MUST_RETURN",
        "FA-1005": "HELD",
        "FA-1006": "APPROVED",
    }


def test_a_replaced_document_takes_the_decision_away(desk):
    old = token(desk, "FA-1001")
    desk.break_it(ROOM, "FA-1001", "replace")
    with pytest.raises(Problem, match="Nothing was decided.*version 2") as e:
        desk.decide(ROOM, "examiner-a", "FA-1001", old, "APPROVE", "")
    assert e.value.status == 409
    now = desk.detail(ROOM, "FA-1001", True)
    assert (now["status"], now["version"], now["decisions"]) == ("MUST_RETURN", 2, [])
    assert {c["key"] for c in now["checks"] if c["result"] != "PASS"} == {"signer", "sworn"}
    desk.decide(ROOM, "examiner-a", "FA-1001", now["token"], "RETURN", "")
    assert "Same person: " in desk.detail(ROOM, "FA-1001", True)["letter"]


def test_a_lost_answer_gives_one_access_number(desk):
    desk.break_it(ROOM, "FA-1002", "answer_lost")
    desk.decide(ROOM, "examiner-a", "FA-1002", token(desk, "FA-1002"), "APPROVE", "")
    d = desk.detail(ROOM, "FA-1002", True)
    tries = [(a["attempt"], a["error"], a["wait"]) for a in d["attempts"] if a["step"] == "IssueAccess"]
    assert tries == [(1, "States.Timeout", 2.0), (2, None, None)]
    assert d["status"] == "APPROVED" and len(d["access_numbers"]) == 1
    issued = [t for t in d["trail"] if t["action"] == "APPROVED"]
    assert [t["detail"]["access"] for t in issued] == d["access_numbers"]


def test_two_examiners_decide_at_once(desk):
    t = token(desk, "FA-1001")

    def go(i):
        try:
            desk.decide(ROOM, f"examiner-{'ab'[i % 2]}", "FA-1001", t, "APPROVE" if i % 3 else "RETURN", WHY)
            return 1
        except Problem as e:
            assert e.status == 409
            return 0

    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(go, range(8))) == 1
    assert len([x for x in desk.detail(ROOM, "FA-1001", True)["trail"] if x["action"] == "DECIDED"]) == 1


def test_an_open_point_needs_a_reason_and_a_second_examiner(desk):
    t = token(desk, "FA-1003")
    with pytest.raises(Problem, match="Write down why"):
        desk.decide(ROOM, "examiner-a", "FA-1003", t, "APPROVE", "ok")
    desk.decide(ROOM, "examiner-a", "FA-1003", t, "APPROVE", WHY)
    assert desk.detail(ROOM, "FA-1003", True)["status"] == "SECOND"
    with pytest.raises(Problem, match="second examiner") as e:
        desk.decide(ROOM, "examiner-a", "FA-1003", t, "APPROVE", WHY)
    assert e.value.status == 403
    desk.decide(ROOM, "examiner-b", "FA-1003", t, "APPROVE", "")
    assert desk.detail(ROOM, "FA-1003", True)["status"] == "APPROVED"


def test_a_first_approval_does_not_carry_over_to_a_new_document(desk):
    desk.decide(ROOM, "examiner-a", "FA-1003", token(desk, "FA-1003"), "APPROVE", WHY)
    d = desk.detail(ROOM, "FA-1003", True)
    desk.replace(ROOM, "filer", "FA-1003", None, d["document"])
    again = desk.detail(ROOM, "FA-1003", True)
    assert (again["status"], again["decisions"]) == ("REVIEW", [])


def test_a_failed_check_cannot_be_approved(desk):
    with pytest.raises(Problem, match="Notary in office"):
        desk.decide(ROOM, "examiner-a", "FA-1004", token(desk, "FA-1004"), "APPROVE", WHY)


def test_support_goes_on_from_the_failed_step(desk):
    held = desk.detail(ROOM, "FA-1005", True)
    assert held["failure"]["step"] == "ReadDocument" and len(held["attempts"]) == 4
    desk.redrive(ROOM, "support", "FA-1005")
    assert desk.detail(ROOM, "FA-1005", True)["status"] == "READY"
    with pytest.raises(Problem, match="not held"):
        desk.redrive(ROOM, "support", "FA-1005")


def test_a_step_that_oversteps_its_policy_is_stopped(desk):
    desk.break_it(ROOM, "FA-1001", "overreach")
    d = desk.detail(ROOM, "FA-1001", True)
    assert d["status"] == "HELD"
    assert d["failure"]["cause"] == "CheckApplication is not allowed s3:DeleteObject on submissions/documents/FA-1001.txt."
    assert d["document"].startswith("AUTHENTICATION")
    desk.redrive(ROOM, "support", "FA-1001")
    assert desk.detail(ROOM, "FA-1001", True)["status"] == "READY"


def test_the_same_submission_twice_is_one_application(desk):
    d = desk.detail(ROOM, "FA-1001", True)
    form = {**d["form"], "tax_number": "11-1111111"}

    def send(_):
        return desk.submit(ROOM, "filer", "same-key-1", form, d["document"])

    with ThreadPoolExecutor(6) as pool:
        assert set(pool.map(send, range(6))) == {"FA-1007"}
    with pytest.raises(Problem, match="different application"):
        desk.submit(ROOM, "filer", "same-key-1", form, "something else")


def test_two_applications_of_one_filer_cannot_both_be_approved(desk):
    d = desk.detail(ROOM, "FA-1001", True)
    twin = desk.submit(ROOM, "filer", "another-key", d["form"], d["document"])
    assert desk.detail(ROOM, twin, True)["status"] == "READY"
    desk.decide(ROOM, "examiner-a", "FA-1001", d["token"], "APPROVE", "")
    with pytest.raises(Problem, match="FA-1001 was approved for this tax number"):
        desk.decide(ROOM, "examiner-a", twin, token(desk, twin), "APPROVE", "")


def test_an_approved_application_takes_no_new_document(desk):
    with pytest.raises(Problem, match="already decided"):
        desk.replace(ROOM, "filer", "FA-1006", None, "x")


def test_the_trail_cannot_be_edited_through_the_database_rules(desk):
    with desk.store.write() as db:
        for sql in ("update audit set actor = 'x'", "delete from audit where seq = 1"):
            with pytest.raises(sqlite3.IntegrityError, match="append-only"):
                db.execute(sql)


@pytest.mark.parametrize(("what", "word"), [("audit", "was changed"), ("document", "not the one decided on")])
def test_rewriting_history_is_found(desk, what, word):
    assert desk.verify(ROOM)["problems"] == []
    desk.tamper(ROOM, what)
    found = desk.verify(ROOM)["problems"]
    assert len(found) == 1 and word in found[0]["text"]
    with desk.store.write() as db, pytest.raises(sqlite3.IntegrityError):
        db.execute("update audit set actor = 'x'")


def test_rooms_are_separate_and_a_reset_starts_over(desk):
    other = "s" * 16
    desk.enter(other)
    desk.decide(ROOM, "examiner-a", "FA-1001", token(desk, "FA-1001"), "APPROVE", "")
    assert desk.detail(other, "FA-1001", True)["status"] == "READY"
    desk.reset(ROOM)
    assert desk.detail(ROOM, "FA-1001", True)["status"] == "READY"
    assert desk.verify(ROOM)["problems"] == []


def test_a_late_decision_on_a_held_application_says_it_is_held(desk):
    old = token(desk, "FA-1001")
    desk.break_it(ROOM, "FA-1001", "storage_down")
    with pytest.raises(Problem, match="Nothing was decided. FA-1001 is held for support") as e:
        desk.decide(ROOM, "examiner-a", "FA-1001", old, "APPROVE", "")
    assert e.value.status == 409


def test_an_approval_and_a_new_document_at_once_cannot_both_win(desk):
    for number in ("FA-1001", "FA-1002"):
        t, text = token(desk, number), desk.detail(ROOM, number, True)["document"]

        def approve(number=number, t=t):
            desk.decide(ROOM, "examiner-a", number, t, "APPROVE", "")

        def send(number=number, text=text):
            desk.replace(ROOM, "filer", number, None, text)

        def won(f):
            try:
                f()
                return 1
            except Problem as e:
                assert e.status == 409
                return 0

        with ThreadPoolExecutor(2) as pool:
            assert sum(pool.map(won, (approve, send))) == 1


def test_a_returned_application_takes_a_corrected_document(desk):
    good = desk.detail(ROOM, "FA-1004", True)["document"]
    desk.decide(ROOM, "examiner-a", "FA-1004", token(desk, "FA-1004"), "RETURN", "")
    fixed = "\n".join(line if "commission" not in line else "commission expires: 2099-01-01" for line in good.splitlines())
    desk.replace(ROOM, "filer", "FA-1004", None, fixed)
    d = desk.detail(ROOM, "FA-1004", True)
    assert (d["status"], d["version"]) == ("READY", 2)
    assert desk.verify(ROOM)["problems"] == []
