"""A stop in the middle of one message: inbox state, version posted and journal lines go in together or not at all."""

from helpers import delivery, fresh

from orderpost import db, engine


def ledger(conn):
    rows = conn.execute("SELECT account, sum(debit_cents), sum(credit_cents), sum(units) FROM journal_line GROUP BY 1")
    return [tuple(r) for r in rows], [r["state"] for r in engine.inbox_rows(conn)]


def test_a_stop_at_every_write_ends_in_the_same_ledger(tmp_path):
    whole = fresh()
    engine.deliver(whole, delivery())
    wanted = ledger(whole)
    stops = 0
    while True:
        path = str(tmp_path / f"{stops}.db")
        conn = fresh(path)
        inbox_id = engine.receive(conn, delivery())
        conn.stop_after = stops
        try:
            engine.process(conn, inbox_id)
        except db.Stop:
            conn.close()
            again = db.open_existing(path)
            assert again.execute("SELECT count(*) FROM journal_line").fetchone()[0] == 0
            engine.resume(again)
            assert ledger(again) == wanted
            stops += 1
            continue
        break
    assert stops >= 7
