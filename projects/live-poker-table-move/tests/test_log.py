import pytest

from tablemove.log import DuplicateClick, Log, StaleOwner


def test_a_late_write_by_the_old_owner_is_refused():
    log = Log()
    old = log.open_table(7, "A")
    log.append(7, old, 1, "act", 10.0, {"seat": 1}, click_id="c1")
    new = log.take(7, "B", 11.0)
    assert new == old + 1
    with pytest.raises(StaleOwner):
        log.append(7, old, 1, "act", 12.0, {"seat": 2}, click_id="c2")
    log.append(7, new, 1, "act", 12.5, {"seat": 2}, click_id="c2")
    assert [r["click_id"] for r in log.records(7) if r["kind"] == "act"] == ["c1", "c2"]


def test_a_click_is_written_once():
    log = Log()
    owner = log.open_table(7, "A")
    log.append(7, owner, 1, "act", 10.0, {"seat": 1}, click_id="c1")
    with pytest.raises(DuplicateClick):
        log.append(7, owner, 1, "act", 10.4, {"seat": 1}, click_id="c1")
    assert len([r for r in log.records(7) if r["click_id"] == "c1"]) == 1


def test_the_rule_sits_in_the_database_and_not_in_the_caller():
    log = Log()
    log.open_table(7, "A")
    log.take(7, "B", 1.0)
    with pytest.raises(Exception, match="stale owner"):
        log.db.execute("INSERT INTO log(tbl, owner_no, hand_no, kind, t, data) VALUES (7, 1, 1, 'act', 2, '{}')")
