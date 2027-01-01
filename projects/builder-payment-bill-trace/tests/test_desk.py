"""Who may write what, and what a person's approval releases."""

import sqlite3

import pytest

from paytrace import db, flow


@pytest.fixture
def desk(tmp_path):
    return flow.Desk(tmp_path / "a.sqlite")


def pay_lines(state):
    return [r["line"] for r in state["result"]["lines"] if r["verdict"] == "pay"]


def plumbing(state):
    return next(r for r in state["result"]["lines"] if r["line"] == "plumbing")


def refused(call):
    with pytest.raises(flow.Refused) as info:
        call()
    return str(info.value)


def count_rows(desk, table):
    return sqlite3.connect(desk.path).execute(f"SELECT count(*) FROM {table}").fetchone()[0]


FORBIDDEN = [
    "INSERT INTO approval (loan_id, version, lines, at) VALUES ('here', 1, '[]', 'x')",
    'INSERT INTO "release" (loan_id, version, lines, cents, at) VALUES (\'here\', 1, \'[]\', 1, \'x\')',
    "INSERT INTO paid_bill (loan_id) VALUES ('here')",
    "UPDATE budget SET budget_cents = 0",
    "UPDATE record SET what = 'x'",
    "DELETE FROM record",
    "DELETE FROM paid_bill",
    "DROP TABLE approval",
    "PRAGMA writable_schema = 1",
    "ATTACH DATABASE ':memory:' AS other",
    "CREATE TABLE t (x)",
]


@pytest.mark.parametrize("sql", FORBIDDEN)
def test_the_database_refuses_the_reader_every_write_but_findings_and_record(desk, sql):
    desk.check()
    with pytest.raises(sqlite3.DatabaseError, match="not authorized"):
        desk.reader.execute(sql)


@pytest.mark.parametrize("sql", FORBIDDEN[1:])
def test_the_approver_may_only_write_approvals(desk, sql):
    desk.check()
    with pytest.raises(sqlite3.DatabaseError, match="not authorized"):
        desk.approver.execute(sql)


def test_the_record_can_only_be_added_to(desk):
    desk.check()
    plain = sqlite3.connect(desk.path)
    for sql in ("UPDATE record SET what = 'x'", "DELETE FROM record"):
        with pytest.raises(sqlite3.DatabaseError, match="only be added to"):
            plain.execute(sql)


def test_nothing_is_released_without_an_approval(desk):
    state = desk.check()
    assert count_rows(desk, '"release"') == 0
    assert "no approval" in refused(lambda: desk.release(1, pay_lines(state)))
    with pytest.raises(sqlite3.DatabaseError):
        db.open_releaser(desk.path).execute(
            'INSERT INTO "release" (loan_id, version, lines, cents, at) VALUES (\'here\', 1, \'[]\', 1, \'x\')')


def test_approval_releases_the_four_lines_once(desk):
    state = desk.check()
    after = desk.approve(1, pay_lines(state))
    assert after["released"][0]["cents"] == 53_730_00
    refused(lambda: desk.approve(1, pay_lines(state)))
    refused(lambda: desk.release(1, pay_lines(state)))
    assert count_rows(desk, '"release"') == 1


def test_the_held_line_cannot_be_approved(desk):
    state = desk.check()
    assert "held" in refused(lambda: desk.approve(1, [*pay_lines(state), "plumbing"]))


def test_an_approval_for_an_older_version_releases_nothing(desk):
    state = desk.check()
    lines = pay_lines(state)
    db.open_approver(desk.path).execute(
        "INSERT INTO approval (loan_id, version, lines, at) VALUES ('here', 1, ?, 'x')", (flow.key(lines),))
    desk.send("renumbered")
    assert "older version" in refused(lambda: desk.release(1, lines))
    assert "older version" in refused(lambda: desk.approve(1, lines))


def test_the_right_bill_is_paid(desk):
    desk.check()
    state = desk.send("right")
    assert state["version"] == 2 and state["result"]["payable"] == 70_335_00
    assert plumbing(state)["verdict"] == "pay" and "moved" in state["result"]["moved"].lower()


def test_a_new_number_does_not_help(desk):
    desk.check()
    state = desk.send("renumbered")
    assert plumbing(state)["verdict"] == "hold"
    assert plumbing(state)["reasons"][0]["text"].startswith(
        "New number, same work: 9 of 9 lines, both dates and the amount are those of the bill paid on June 12")


def test_a_letter_is_no_bill(desk):
    desk.check()
    state = desk.send("letter")
    reason = plumbing(state)["reasons"][0]
    assert plumbing(state)["verdict"] == "hold" and reason["code"] == "not_a_bill"
    assert reason["who"] == "the payment team lead" and reason["question"].endswith("?")


def test_a_new_paper_after_approval_leaves_the_approved_version_alone(desk):
    state = desk.check()
    desk.approve(1, pay_lines(state))
    before = desk.version_result(1)
    state = desk.send("right")
    assert desk.version_result(1) == before
    assert [r["verdict"] for r in state["result"]["lines"]].count("released") == 4
    assert state["result"]["payable"] == 16_605_00
    state = desk.approve(2, ["plumbing"])
    assert sum(r["cents"] for r in state["released"]) == 70_335_00


def test_visitors_do_not_see_each_other(tmp_path):
    one, two = flow.Desk(tmp_path / "1.sqlite"), flow.Desk(tmp_path / "2.sqlite")
    one.approve(1, pay_lines(one.check()))
    assert two.check()["released"] == []
