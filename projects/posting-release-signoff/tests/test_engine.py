"""Every expected number here was worked out on paper from the SQL, before the engine existed."""
import pytest

from postdrill.engine import DrillError, Schedule, drill, run
from postdrill.release import parse


def one(text, path, fault="none", point=0, mix="solo"):
    return run(parse(text), Schedule(path, fault, point, mix), trace=True)


# Old handler steps: 0 BEGIN 1 INSERT 2 SKIP 3 UPDATE 4 outbox 5 COMMIT 6 ACK. Point n = after n steps.
def test_todays_version_survives_every_fault(round1):
    result = drill(parse(round1))
    assert result.cells["BB"].total > 0 and result.cells["BB"].failed == 0


def test_crash_after_commit_then_new_version_posts_twice(round1):
    out = one(round1, "BN", "crash", 6)
    assert out.failed.keys() == {"once"}
    assert out.balances == {"A": 150_000, "B": 100_000}  # 1,000 + 250 + 250


def test_crash_before_commit_leaves_nothing_behind(round1):
    assert one(round1, "BN", "crash", 5).failed == {}


def test_backfill_covers_what_was_posted_before_the_migration(round2):
    assert one(round2, "BN", "crash", 6).failed == {}


def test_backfill_does_not_cover_an_old_instance_still_running(round2):
    assert one(round2, "MN", "crash", 6).failed.keys() == {"once"}


def test_new_then_old_posts_twice_once_the_index_is_gone(round2):
    # New: 0 BEGIN 1 INSERT 2 SKIP 3 INSERT 4 UPDATE 5 outbox 6 COMMIT 7 PUBLISH 8 ACK
    assert one(round2, "NM", "crash", 7).failed.keys() == {"once"}


def test_publish_after_commit_is_lost_with_the_process(round1):
    # New in round 1: ... 5 COMMIT 6 PUBLISH 7 ACK
    assert one(round1, "NN", "crash", 6).failed.keys() == {"told"}
    assert one(round1, "NN", "crash", 7).failed == {}


def test_key_without_institution_drops_the_other_banks_deposit(round1):
    out = one(round1, "NN", "none", 0, "other_after")
    assert "apart" in out.failed
    assert out.balances == {"A": 125_000, "B": 100_000}  # B should have 1,090.00


def test_rollback_fails_once_the_rollout_has_posted_something_twice(round2):
    # Two rows for one deposit exist, so the unique index cannot be built again.
    out = one(round2, "MNR", "crash", 6)
    assert out.failed.keys() == {"runs"}
    assert "rollback script stops: UNIQUE" in out.failed["runs"]
    assert one(round2, "NNR", "crash", 7).failed == {}


def test_plain_insert_against_a_kept_index_is_a_poison_message(safe):
    head, new = safe.split("-- @new")
    new = new.replace("INSERT OR IGNORE INTO ledger_entry", "INSERT INTO ledger_entry", 1)
    out = one(head + "-- @new" + new, "MN", "crash", 6)
    assert out.failed.keys() == {"runs"}
    assert "UNIQUE" in out.failed["runs"]


def test_pause_catches_a_check_outside_the_transaction(safe):
    # Two instances both look, both find nothing, both post.
    head, tail = safe.split("-- @new")
    rollback = tail.split("-- @rollback")[1]
    new = """
SELECT 1 FROM ledger_entry WHERE tenant_id = :tenant_id AND event_id = :event_id;
SKIP IF FOUND;
BEGIN;
UPDATE account SET balance_cents = balance_cents + :amount_cents
  WHERE tenant_id = :tenant_id AND account_no = :account_no;
INSERT OR IGNORE INTO ledger_entry (tenant_id, account_no, event_id, amount_cents)
  VALUES (:tenant_id, :account_no, :event_id, :amount_cents);
INSERT INTO outbox (tenant_id, event_id) VALUES (:tenant_id, :event_id);
COMMIT;
ACK;

"""
    text = head + "-- @new" + new + "-- @rollback" + rollback
    assert one(text, "NN", "crash", 7).failed == {}
    out = one(text, "NN", "pause", 2)
    assert out.failed.keys() == {"balance"}
    assert out.balances["A"] == 150_000


def test_dedupe_on_amount_loses_a_second_real_deposit(round2):
    text = round2.replace("(:tenant_id, :event_id);\nSKIP", "(:tenant_id, :account_no || :amount_cents);\nSKIP")
    out = one(text, "NN", "none", 0, "same")
    assert out.failed.keys() == {"lost"}


def test_rename_breaks_old_instances_and_other_readers(rename):
    assert one(rename, "MM").failed.keys() >= {"runs"}
    assert one(rename, "NN").failed.keys() == {"shape"}
    assert one(rename, "NR", "dup").failed == {}


def test_verdicts_by_plan(round1, round2, safe):
    def plans(text):
        return {(k, way): p.failed == 0 for k, ways in drill(parse(text)).plans.items() for way, p in ways.items()}

    assert not any(plans(round1).values())
    assert plans(round2) == {("rolling", "forward"): False, ("rolling", "back"): False,
                             ("drain", "forward"): True, ("drain", "back"): True}
    assert all(plans(safe).values())


def test_own_requirement_is_run_against_the_real_tables(safe):
    text = safe + "\n-- @check One outbox row per deposit\nSELECT * FROM outbox GROUP BY tenant_id, event_id HAVING COUNT(*) > 1;\n"
    assert "check1" not in one(text, "NN", "dup").failed
    text = safe + "\n-- @check Never\nSELECT * FROM drill_event;\n"
    assert "check1" in one(text, "NN").failed


@pytest.mark.parametrize("sql", [
    "WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM n) SELECT count(*) FROM n;",
    "SELECT load_extension('x');",
    "DELETE FROM drill_event;",
    "SELECT * FROM pragma_database_list;",
    "SELECT random();",
])
def test_hostile_sql_is_refused(round1, sql):
    with pytest.raises(DrillError):
        drill(parse(round1.replace("PUBLISH;", sql + "\nPUBLISH;")))


def test_conflict_that_ends_the_transaction_is_a_finding_not_a_crash(round1):
    result = drill(parse(round1.replace("INSERT OR IGNORE INTO processed", "INSERT OR ROLLBACK INTO processed")))
    assert result.requirements["rolling"]["runs"].failed > 0


def test_same_file_same_answer(round1):
    a, b = drill(parse(round1)), drill(parse(round1))
    assert a.as_dict() == b.as_dict()
