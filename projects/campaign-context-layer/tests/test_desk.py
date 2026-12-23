import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from campaigndesk import context
from campaigndesk.api import app, store

client = TestClient(app)
DBT = Path(__file__).resolve().parents[1] / "dbt"


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    store.reset()


def ask(q):
    return client.post("/api/ask", json={"question": q}).json()


def test_bad_night_is_held_then_published_after_quarantine():
    before = ask("spend")["rows"]
    held = client.post("/api/load").json()
    assert held["held"] and held["blocked_columns"] == ["patient_name"]
    assert sorted(t["test"] for t in held["tests"] if t["failures"]) == ["relationships", "unique"]
    assert ask("spend")["rows"] == before and ask("spend")["stale"]
    assert not client.get("/api/note", params={"client": "Blue Mesa Medical"}).json()["ready"]
    done = client.post("/api/quarantine").json()
    assert not done["held"] and len(done["quarantined"]) == 2
    assert ask("spend")["rows"][0][0] > before[0][0]
    assert client.get("/api/note", params={"client": "Blue Mesa Medical"}).json()["ready"]


def test_cost_per_referral_is_a_ratio_of_totals():
    spend, refs = ask("total spend")["rows"][0][0], ask("referrals")["rows"][0][0]
    assert ask("cost per referral")["rows"][0][0] == pytest.approx(spend / refs, abs=0.01)


def test_refusals():
    assert "patient" in ask("Which patients were referred?")["reason"]
    assert "cannot be split by channel" in ask("Referrals by channel")["reason"]
    assert "No governed metric" in ask("will churn rise next year")["reason"]


def test_filter_values_are_bound_not_inlined():
    got = ask("Spend by channel for Blue Mesa Medical")
    assert got["filters"] == ["Blue Mesa Medical"] and "Blue Mesa" not in got["sql"]


def test_a_model_cannot_invent_a_metric():
    assert context.pick("how are we doing", chat=lambda *a: '{"metric": "profit"}')[0] is None
    got = context.pick("how are we doing", chat=lambda *a: '{"metric": "referrals", "dimension": "moon"}')
    assert got[:2] == ("referrals", None)


def test_every_card_column_is_described():
    for card in context.cards():
        assert card["limits"] and all(c["meaning"] for c in card["columns"])


def test_the_project_builds_and_tests_under_dbt(tmp_path, monkeypatch):
    """The same models and tests under real dbt, on a clean night and on the bad one."""
    dbt = pytest.importorskip("dbt.cli.main")
    import duckdb

    from campaigndesk import feeds

    def build(media, refs):
        path = str(tmp_path / f"{len(os.listdir(tmp_path))}.duckdb")
        db = duckdb.connect(path)
        db.execute("create table media_delivery (week_start varchar, campaign_id varchar, channel varchar,"
                   " spend double, clicks integer, quarantined boolean)")
        db.execute("create table referrals (referral_id varchar, week_start varchar, campaign_id varchar,"
                   " referrals integer, quarantined boolean)")
        db.execute("create table crm_accounts (campaign_id varchar, client_name varchar, service_line varchar,"
                   " market varchar)")
        db.executemany("insert into crm_accounts values (?, ?, ?, ?)", feeds.CAMPAIGNS)
        db.executemany("insert into media_delivery values (?, ?, ?, ?, ?, ?)", media)
        db.executemany("insert into referrals values (?, ?, ?, ?, ?)", refs)
        db.close()
        monkeypatch.setenv("DUCKDB_PATH", path)
        return dbt.dbtRunner().invoke(["build", "--project-dir", str(DBT), "--profiles-dir", str(DBT),
                                       "--target-path", str(tmp_path / "target"), "--log-path", str(tmp_path / "log")])

    assert build(*feeds.rows(0)).success
    media, refs, _ = feeds.tonight(1)
    bad = build(media, refs)
    failed = sorted(r.node.name.split("_")[0] for r in bad.result if str(r.status) == "fail")
    assert not bad.success and failed == ["relationships", "unique"]
