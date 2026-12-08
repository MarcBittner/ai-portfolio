import pytest

from qtune import advisor, db
from qtune.cases import BAD_PROPOSALS, BY_ID
from qtune.verify import Rejected, check_sql, verify

BASE = db.build()


@pytest.mark.parametrize("cid", ["timeline-deep-page", "unread-inbox", "day-total", "weekly-steps"])
def test_deterministic_fix_is_verified(cid):
    r = verify(BASE, BY_ID[cid], advisor.deterministic(BY_ID[cid]))
    assert r["same_rows"] and r["gain"] >= 2 and r["rows"] > 0


def test_partial_index_used_for_unread():
    r = verify(BASE, BY_ID["unread-inbox"], advisor.deterministic(BY_ID["unread-inbox"]))
    assert r["index"]["where"] == "read_at IS NULL"
    assert any("USING INDEX idx_coach_messages" in ln for ln in r["plan_after"])


def test_rollup_rewrite_reads_rollup_table():
    r = verify(BASE, BY_ID["weekly-steps"], advisor.deterministic(BY_ID["weekly-steps"]))
    assert r["rollup"] and "daily_rollup" in r["rewrite_sql"]


@pytest.mark.parametrize("bad", BAD_PROPOSALS, ids=lambda b: b["id"])
def test_bad_proposals_rejected(bad):
    with pytest.raises(Rejected):
        verify(BASE, BY_ID[bad["case"]], bad["proposal"])


@pytest.mark.parametrize("sql", ["DELETE FROM members", "SELECT 1 -- x", "SELECT 1; SELECT 2",
                                 "SELECT * FROM members WHERE id IN (SELECT 1) /* x */",
                                 "SELECT load_extension('x')"])
def test_sql_gate(sql):
    with pytest.raises(Rejected):
        check_sql(sql)


def test_useless_index_rejected():
    with pytest.raises(Rejected, match="does not use|does not help|scans"):
        verify(BASE, BY_ID["member-profile"], {"index": {"columns": ["plan"]}, "rewrite_sql": None})


def test_empty_proposal_rejected():
    with pytest.raises(Rejected):
        verify(BASE, BY_ID["unread-inbox"], {"index": None, "rewrite_sql": None})


def test_partial_condition_must_be_null_test():
    with pytest.raises(Rejected, match="partial"):
        verify(BASE, BY_ID["unread-inbox"],
               {"index": {"columns": ["coach_id"], "where": "1=1; DROP TABLE members"},
                "rewrite_sql": None})


def test_base_data_not_mutated_by_verify():
    verify(BASE, BY_ID["unread-inbox"], advisor.deterministic(BY_ID["unread-inbox"]))
    names = {r[0] for r in BASE.execute("SELECT name FROM sqlite_master")}
    assert not any(n.startswith("idx_") or n == "daily_rollup" for n in names)


def test_migration_plan_is_lock_safe():
    steps = advisor.migration_plan({"name": "i", "table": "t", "columns": "a", "where": ""}, False)
    sqls = [s["sql"] for s in steps if s["sql"]]
    assert sqls[0].startswith("SET lock_timeout") and "CONCURRENTLY" in sqls[1]
    assert sqls[-1].startswith("DROP INDEX CONCURRENTLY")
