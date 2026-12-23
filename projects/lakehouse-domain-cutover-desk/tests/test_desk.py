import ast

import pytest
import yaml
from fastapi.testclient import TestClient

from cutdesk import bundle, engine
from cutdesk.app import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset", json={})


def test_expectations_drop_bad_rows_and_dedupe_keeps_latest():
    s = client.post("/api/run", json={}).json()
    assert s["counts"] == {"bronze": 14, "after_dedupe": 12, "silver": 10, "gold": 6}
    assert {(q["order_id"], q["expectation"]) for q in s["quarantine"]} == {
        ("O107", "positive_amount"), ("O108", "known_customer")}


def test_every_difference_has_a_cause_that_adds_up():
    recon = client.post("/api/run", json={}).json()["reconciliation"]
    assert not [r for r in recon if r["status"] == "unexplained"]
    assert [r for r in recon if r["status"] == "needs_sign_off"]


def test_a_changed_legacy_figure_is_unexplained(monkeypatch):
    monkeypatch.setattr(engine.data, "LEGACY_REPORT", [("2026-03-02", "west", "999.00")])
    out = engine.reconcile(engine.connect(), set())
    assert next(r for r in out if r["key"] == "2026-03-02|west")["status"] == "unexplained"


def test_promotion_needs_sign_off_and_classification():
    s = client.post("/api/run", json={}).json()
    assert client.post("/api/approve", json={}).status_code == 409
    for r in s["reconciliation"]:
        if r["status"] == "needs_sign_off":
            assert client.post("/api/accept", json={"key": r["key"]}).status_code == 200
    s = client.post("/api/classify", json={"column": "tax_id", "classification": "personal"}).json()
    assert s["blockers"] == []
    assert client.post("/api/approve", json={}).json()["approved"] is True
    s = client.post("/api/classify", json={"column": "region", "classification": "public"}).json()
    assert s["approved"] is False


def test_row_filter_and_masks():
    west = client.get("/api/view/sales_west").json()["rows"]
    assert [r["customer_id"] for r in west] == ["C01"]
    assert west[0]["full_name"] == "***" and west[0]["email"] == "***@example.com" and west[0]["tax_id"] == "***"
    owner = client.get("/api/view/data_owner").json()["rows"]
    assert len(owner) == 5 and owner[0]["full_name"] == "Ana Reyes"
    assert owner[0]["tax_id"] == "***"
    assert client.get("/api/view/nobody").status_code == 409


def test_bundle_parses_and_covers_personal_columns():
    files = bundle.files({"email": "personal", "tax_id": "personal", "region": "internal"})
    assert yaml.safe_load(files["databricks.yml"])["targets"]["prod"]["mode"] == "production"
    assert yaml.safe_load(files[".github/workflows/deploy.yml"])["jobs"]["deploy"]["environment"] == "prod"
    ast.parse(files["src/pipeline.py"])
    for column in ("email", "tax_id"):
        assert f"SET MASK main.orders.mask_{column}" in files["governance.sql"]
    assert "mask_region" not in files["governance.sql"]
    assert client.get("/api/bundle/src/pipeline.py").status_code == 200
    assert client.get("/api/bundle/nope").status_code == 404
