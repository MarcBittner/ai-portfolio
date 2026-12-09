import pytest

from colsync import ask, diagnose, llm
from colsync.decode import UNCHANGED, Change, lsn_int, parse
from colsync.reconcile import evidence, reconcile
from colsync.warehouse import Loader


def row(i, note="n", amount=100):
    return {"id": i, "customer_id": 1, "status": "paid", "region": "amer",
            "amount_cents": amount, "note": note}


def test_decoder_handles_quotes_nulls_and_unchanged_values():
    c = parse(1, "table public.orders: UPDATE: id[bigint]:7 status[text]:'it''s a b[x]:1' "
                 "region[text]:null note[text]:unchanged-toast-datum")
    assert c.op == "U"
    assert c.values == {"id": 7, "status": "it's a b[x]:1", "region": None, "note": UNCHANGED}
    assert parse(1, "BEGIN 5") is None
    assert lsn_int("1/A") == (1 << 32) + 10


CHANGES = [Change(11, "I", "orders", row(3)),
           Change(12, "U", "orders", {**row(1, amount=5), "note": UNCHANGED}),
           Change(13, "D", "orders", {"id": 2})]
EXPECTED = [row(1, "big", 5), row(3)]


@pytest.mark.parametrize("flags,cause", [
    ({}, "healthy"),
    ({"skip_deletes": True}, "deletes_dropped"),
    ({"append_inserts": True}, "replay_duplicated"),
    ({"null_unchanged": True}, "toast_nulled"),
])
def test_loader_defects_are_detected(tmp_path, flags, cause):
    loader = Loader(tmp_path, **flags)
    loader.snapshot([row(1, "big"), row(2)], 10)
    # The batch arrives twice, as after a crash before acknowledgement.
    loader.apply(CHANGES)
    loader.apply(CHANGES)
    assert diagnose.verdict(reconcile(EXPECTED, loader.rows())) == cause


def test_new_column_is_evolved_or_reported_missing(tmp_path):
    change = [Change(11, "U", "orders", {**row(1), "discount_cents": 9})]
    source = [{**row(1), "discount_cents": 9}]
    good, bad = Loader(tmp_path / "g"), Loader(tmp_path / "b", pinned_columns=True)
    for loader in (good, bad):
        loader.snapshot([row(1)], 10)
        loader.apply(change)
    assert reconcile(source, good.rows())["clean"]
    assert diagnose.verdict(reconcile(source, bad.rows())) == "column_not_replicated"


def broken():
    report = reconcile([row(1)], [row(1), row(2)])
    return report, evidence(report, ["initial copy", "batch"])


def reply(text):
    return lambda *a, **k: {"text": text, "tier": "fallback", "model": "m", "label": "l"}


def test_model_diagnosis_is_checked():
    report, items = broken()
    ok = diagnose.diagnose(report, items, chat=reply(
        '{"cause":"deletes_dropped","evidence":["E2"],"why":"x"}}'))
    assert ok["model"]["status"] == "verified"
    for text in ('{"cause":"toast_nulled","evidence":["E2"]}',
                 '{"cause":"deletes_dropped","evidence":["E99"]}', "no idea"):
        out = diagnose.diagnose(report, items, chat=reply(text))
        assert out["model"]["status"] == "rejected"
        assert out["cause"] == "deletes_dropped"


def test_review_rejects_invented_numbers_and_blame():
    report, items = broken()
    out = diagnose.review("deletes_dropped", report, items,
                          chat=reply("A careless engineer lost 4000 rows."))
    assert out["source"] == "template" and "4000" in out["detail"] and "careless" in out["detail"]


@pytest.mark.parametrize("sql", [
    "DELETE FROM orders", "SELECT 1; DROP TABLE orders", "SELECT * FROM pg_authid",
    "SELECT pg_sleep(9) FROM orders", "SELECT read_text('/etc/passwd')",
    "WITH x AS (DELETE FROM orders RETURNING *) SELECT * FROM x", "SELECT secret FROM orders",
])
def test_sql_guard_refuses(sql):
    with pytest.raises(ask.Refused):
        ask.guard(sql, ["id", "status"])


def test_sample_queries_pass_the_guard_and_work_without_a_model():
    columns = list(row(1))
    for question, sql in ask.SAMPLES.items():
        ask.guard(sql, columns)

        def down(*a, **k):
            raise llm.GatewayUnavailable("down")

        assert ask.write_sql(question, columns, chat=down)["source"] == "saved sample query"
