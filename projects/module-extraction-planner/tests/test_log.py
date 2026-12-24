import pytest
from helpers import PAY, parsed

from extraction.errors import InputError
from extraction.log import parse_log

P = "2026-03-02 09:00:0{} UTC [7] {}:  {}"


def lines(*rows):
    return parse_log("\n".join(P.format(i, level, text) for i, (level, text) in enumerate(rows)))


def test_groups_a_transaction_and_keeps_its_tags():
    (tx,) = parsed(PAY).transactions
    assert tx.entry == "payments#create" and tx.pack == "billing"
    assert [sorted(s.sql.writes) for s in tx.statements] == [["payments"], ["policies"]]


def test_interleaved_processes_stay_apart():
    text = "2026-03-02 09:00:00 UTC [1] LOG:  statement: BEGIN\n2026-03-02 09:00:00 UTC [2] app@core LOG:  duration: 0.4 ms  statement: BEGIN\n2026-03-02 09:00:01 UTC [1] LOG:  execute a1: INSERT INTO a (x) VALUES ($1) /*job='J',pack='p'*/\n2026-03-02 09:00:01 UTC [1] DETAIL:  parameters: $1 = 'secret'\n2026-03-02 09:00:01 UTC [2] LOG:  statement: INSERT INTO b\n\t(x) VALUES (1) /*job:K,pack:q*/\n2026-03-02 09:00:02 UTC [2] LOG:  statement: COMMIT\n2026-03-02 09:00:02 UTC [1] LOG:  statement: COMMIT"
    got = {tx.entry: set(tx.statements[0].sql.writes) for tx in parse_log(text).transactions}
    assert got == {"J": {"a"}, "K": {"b"}}


def test_rolled_back_work_is_not_evidence():
    kept = ("LOG", "statement: SELECT 1 FROM c")
    back = lines(kept, ("LOG", "statement: BEGIN"), ("LOG", "statement: INSERT INTO a VALUES (1)"),
                 ("LOG", "statement: ROLLBACK"))
    failed = lines(kept, ("LOG", "statement: BEGIN"), ("LOG", "statement: INSERT INTO a VALUES (1)"),
                   ("ERROR", "duplicate key"), ("LOG", "statement: COMMIT"))
    assert [len(x.transactions) for x in (back, failed)] == [1, 1]


def test_savepoint_rollback_drops_only_the_inner_part():
    got = lines(("LOG", "statement: BEGIN"), ("LOG", "statement: INSERT INTO a VALUES (1)"),
                ("LOG", "statement: SAVEPOINT s1"), ("LOG", "statement: INSERT INTO b VALUES (1)"),
                ("ERROR", "duplicate key"), ("LOG", "statement: ROLLBACK TO SAVEPOINT s1"),
                ("LOG", "statement: COMMIT"))
    assert [set(s.sql.writes) for s in got.transactions[0].statements] == [{"a"}]


def test_a_log_cut_in_the_middle_keeps_the_open_transaction_and_says_so():
    got = lines(("LOG", "statement: BEGIN"), ("LOG", "statement: INSERT INTO a VALUES (1)"))
    assert len(got.transactions) == 1 and "still open" in got.warnings[0]


@pytest.mark.parametrize("text", ["", "hello\nworld", '{"json": true}'])
def test_anything_else_is_refused_with_the_expected_format(text):
    with pytest.raises(InputError, match="PostgreSQL"):
        parse_log(text)


def test_requests_are_told_apart_by_id_or_by_a_pause():
    def runs(*rows):
        text = "\n".join(f"2026-03-02 09:00:{sec} UTC [7] LOG:  statement: SELECT * FROM a /*{tag}*/" for sec, tag in rows)
        return len({tx.statements[0].run for tx in parse_log(text).transactions})

    assert runs(("00.1", "job:J"), ("00.2", "job:J"), ("01.9", "job:J")) == 2
    assert runs(("00.1", "job:J,request_id:a"), ("00.2", "job:J,request_id:b"), ("09.0", "job:J,request_id:b")) == 2


@pytest.mark.parametrize("text", [
    "BEGIN; INSERT INTO a VALUES (1); UPDATE b SET x = 1; COMMIT; /*job:J,pack:p*/",
    "INSERT INTO a VALUES (1); UPDATE b SET x = 1 /*job:J,pack:p*/",
])
def test_statements_sent_in_one_message_are_one_transaction(text):
    (tx,) = lines(("LOG", f"statement: {text}")).transactions
    assert [set(s.sql.writes) for s in tx.statements] == [{"a"}, {"b"}] and tx.pack == "p"


def test_an_error_undoes_the_whole_message():
    assert lines(("LOG", "statement: SELECT 1 FROM c"),
                 ("LOG", "statement: INSERT INTO a VALUES (1); UPDATE b SET x = 1"),
                 ("ERROR", "duplicate key")).statements == 1


def test_a_log_that_touches_no_table_is_refused():
    with pytest.raises(InputError, match="no table"):
        lines(("LOG", "statement: BEGIN"), ("LOG", "statement: COMMIT"))
