import pytest
from fastapi.testclient import TestClient

from pubgate.app import app
from pubgate.connector import merge_sql
from pubgate.cost import Assumptions, compare
from pubgate.platform import Platform


@pytest.fixture
def p():
    return Platform()


def rows(p, table):
    return p.wh.execute(f"select id, post_id, amount_usd from raw.{table} order by id").fetchall()


def status(p, table="orders"):
    return next(s for s in p.freshness() if s["table"] == table)


def test_sync_matches_source_including_updates_and_deletes(p):
    p.activity()
    assert status(p)["status"] == "late"
    p.sync()
    assert status(p)["status"] == "current"
    assert rows(p, "orders") == p.source.db.execute("select id, post_id, amount_usd from orders order by id").fetchall()


def test_replay_and_stale_delivery_change_nothing(p):
    first = p.source.changes("orders", 0)
    p.activity()
    p.sync()
    before = rows(p, "orders")
    assert all(r["merged"] == 0 for r in p.connector.replay())
    assert p.connector.apply("orders", first)["merged"] == 0
    assert rows(p, "orders") == before


def test_bad_rows_block_publish_until_quarantined(p):
    good = p.state()["campaigns"]
    p.bad_rows()
    p.sync()
    p.build()
    assert p.published_version == 1 and p.state()["campaigns"] == good
    assert {t["test"] for t in p.tests if t["failures"]} == {
        "relationships stg_orders.post_id", "non_negative stg_orders.amount_usd", "revenue_reconciles"}
    p.quarantine()
    p.build()
    assert p.published_version == 2
    assert len(p.state()["quarantine"]) == 2


def test_renamed_column_holds_one_table_until_mapped(p):
    p.rename_column()
    p.activity()
    p.sync()
    assert status(p)["status"] == "held" and status(p, "posts")["status"] == "current"
    p.map_column()
    p.sync()
    assert status(p)["status"] == "current"
    amount = p.wh.execute("select max(amount_usd) from raw.orders").fetchone()[0]
    assert amount < 241


def test_roles(p):
    assert not p.query("ai_agent", "raw.orders")["allowed"]
    agent = p.query("ai_agent", "creator_performance")
    assert {r["email"] for r in agent["rows"]} == {"masked"} and agent["masked"] == ["email", "payout_usd"]
    assert p.query("finance", "creator_performance")["rows"][0]["email"].endswith("@example.com")


def test_cost_choice_follows_volume():
    out = compare(Assumptions())
    assert {t["table"]: t["choice"] for t in out["tables"]} == {
        "creators": "managed", "campaigns": "managed", "posts": "custom", "orders": "custom"}
    assert out["best_mix_usd"] <= min(out["all_managed_usd"], out["all_custom_usd"])


def test_merge_sql_runs(p):
    p.wh.execute("create table incoming_orders as select *, false as _deleted from raw.orders")
    p.wh.execute("update incoming_orders set _deleted = true, _lsn = _lsn + 1000 where id = 1")
    p.wh.execute(merge_sql("orders"))
    assert p.wh.execute("select count(*) from raw.orders where id = 1").fetchone()[0] == 0


def test_http():
    c = TestClient(app)
    assert c.get("/health").json() == {"status": "ok"}
    assert "source to decision" in c.get("/").text
    assert c.post("/api/actions/reset").json()["version"] == 1
    assert c.post("/api/actions/drop").status_code == 422
    assert c.post("/api/query", json={"role": "root", "dataset": "raw.orders"}).status_code == 422
