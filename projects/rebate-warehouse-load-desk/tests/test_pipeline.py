import pytest
from fastapi.testclient import TestClient

from rebatedw import pipeline, sources
from rebatedw.api import app


def owed(batch):
    return {r["customer_name"]: float(r["rebate_owed"]) for r in pipeline.run(batch, "merge")["published"]}


@pytest.mark.parametrize("batch", [1, 2, 3, 4])
def test_merge_load_matches_billing(batch):
    result = pipeline.run(batch, "merge")
    assert not result["blocked"]
    assert sum(float(r["sales"]) for r in result["published"]) == sources.control_total(batch)


def test_rate_is_the_one_in_force_on_the_sale_date():
    lines = {r["line_id"]: r for r in pipeline.trace(3, "merge", "11-1001")["lines"]}
    assert float(lines["INV-1005/1"]["rebate_rate"]) == 0.03  # late, sold before the amendment
    assert float(lines["INV-1004/1"]["rebate_rate"]) == 0.05


def test_held_sale_is_priced_when_its_contract_arrives():
    assert owed(3)["Granite Pump Works"] == 0
    assert owed(4)["Granite Pump Works"] == 775.0


def test_older_change_delivered_after_a_newer_one_is_ignored():
    con = pipeline.build(2)
    amount = con.execute("SELECT payload->>'amount' FROM ods WHERE key = 'INV-1002/2'").fetchall()
    assert amount == [("5600",)]


def test_vault_is_insert_only():
    before, after = pipeline.build(1), pipeline.build(2)
    sql = "SELECT * FROM sat_invoice_line WHERE load_batch = 1 ORDER BY ALL"
    assert before.execute(sql).fetchall() == after.execute(sql).fetchall()


def test_append_load_is_blocked_and_keeps_the_last_good_report():
    result = pipeline.run(2, "append")
    assert result["blocked"] and result["published_batch"] == 1
    assert result["published"] == pipeline.run(1, "merge")["published"]
    assert {c["name"] for c in result["checks"] if c["status"] == "fail"} == {
        "Sales match the billing app's total", "One fact row per invoice line"}


def test_api():
    client = TestClient(app)
    assert client.get("/health").json() == {"ok": True}
    assert client.get("/").status_code == 200
    assert client.get("/api/run/4").json()["counts"]["dim_customer"] == 4
    assert client.get("/api/table/4/fact_sale").status_code == 200
    assert client.get("/api/table/4/pg_tables").status_code == 404
    assert client.get("/api/run/9").status_code == 404
    assert "04_star.sql" in client.get("/api/sql").json()
