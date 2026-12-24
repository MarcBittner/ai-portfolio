import pytest

from extraction.sql import read_sql, split_statements


@pytest.mark.parametrize("sql,reads,writes", [
    ('SELECT "policies".* FROM "policies" WHERE "policies"."id" = $1 LIMIT $2', {"policies"}, set()),
    ("SELECT * FROM public.a, b x JOIN c ON c.id = x.id, d", {"a", "b", "c", "d"}, set()),
    ("SELECT EXTRACT(year FROM due_on) FROM invoices WHERE a IS DISTINCT FROM b", {"invoices"}, set()),
    ("INSERT INTO payments (id) SELECT id FROM imports", {"imports"}, {"payments"}),
    ("INSERT INTO t (a) VALUES (1) ON CONFLICT (a) DO UPDATE SET a = 2", set(), {"t"}),
    ("UPDATE policies p SET status = 'x' FROM payments WHERE payments.policy_id = p.id", {"payments"}, {"policies"}),
    ("DELETE FROM holds USING policies WHERE policies.id = holds.policy_id", {"policies"}, {"holds"}),
    ("WITH due AS (SELECT * FROM invoices), x AS (SELECT 1) SELECT * FROM due JOIN x ON true", {"invoices"}, set()),
    ("WITH gone AS (DELETE FROM holds RETURNING id) INSERT INTO audit SELECT id FROM gone", set(), {"holds", "audit"}),
    ("SELECT * FROM (SELECT id FROM a) s, generate_series(1, 3) g", {"a"}, set()),
    ("SELECT * FROM (a JOIN b ON a.id = b.id)", {"a", "b"}, set()),
    ("SELECT 'from policies' FROM claims -- join payments", {"claims"}, set()),
    ("SELECT id FROM claims WHERE EXISTS (SELECT 1 FROM policies)", {"claims", "policies"}, set()),
    ("MERGE INTO a USING b ON a.id = b.id WHEN MATCHED THEN UPDATE SET x = 1", {"b"}, {"a"}),
    ("TRUNCATE TABLE a, b", set(), {"a", "b"}),
    ("SELECT 1 FROM pg_class", set(), set()),
])
def test_tables(sql, reads, writes):
    s = read_sql(sql)
    assert (set(s.reads), set(s.writes)) == (reads, writes)


def test_row_locks_are_seen_and_are_not_writes():
    s = read_sql("SELECT * FROM policies JOIN terms ON true WHERE policies.id = 1 FOR NO KEY UPDATE OF policies")
    assert set(s.locks) == {"policies"} and not s.writes
    assert set(read_sql("SELECT * FROM policies FOR UPDATE SKIP LOCKED").locks) == {"policies"}


def test_values_never_leave_the_parser():
    s = read_sql("UPDATE policies SET holder = 'O''Neil', premium = 120.50 WHERE id = $1 /*pack:policies*/")
    assert s.text == "UPDATE policies SET holder = ?, premium = ? WHERE id = $1"
    assert s.columns == {"policies": ["holder", "premium"]}


def test_procedures_hide_their_tables():
    assert read_sql("CALL close_month()").opaque
    assert not read_sql("SELECT 1").opaque


@pytest.mark.parametrize("sql,repeatable", [
    ("UPDATE policies SET status = 'cancelled', updated_at = now() WHERE id = 1", True),
    ('UPDATE "policies" SET "paid_through" = "paid_through" + INTERVAL \'1 month\' WHERE id = 1', False),
    ("UPDATE policies SET balance = (SELECT sum(x) FROM ledger) WHERE id = 1", False),
    ("DELETE FROM holds WHERE id = 1", True),
    ("INSERT INTO ledger (x) VALUES (1)", False),
    ("INSERT INTO ledger (x) VALUES (1) ON CONFLICT DO NOTHING", True),
])
def test_a_write_that_can_be_repeated_without_harm(sql, repeatable):
    assert read_sql(sql).repeatable is repeatable


def test_a_backslash_ends_a_plain_literal_but_not_an_e_literal():
    s = read_sql(r"UPDATE a SET path = 'C:\', holder = 'Jane' WHERE id = 1")
    assert s.text == "UPDATE a SET path = ?, holder = ? WHERE id = ?"
    assert read_sql(r"UPDATE a SET x = E'it\'s', y = 'Jane'").text == "UPDATE a SET x = ?, y = ?"
    assert read_sql("UPDATE a SET x = 1_000, y = 0xFF").text == "UPDATE a SET x = ?, y = ?"


def test_statements_sent_together_are_split_outside_literals():
    assert split_statements("BEGIN; INSERT INTO a VALUES ('x;y'); COMMIT; /*job:J*/") == [
        "BEGIN", "INSERT INTO a VALUES ('x;y')", "COMMIT"]
