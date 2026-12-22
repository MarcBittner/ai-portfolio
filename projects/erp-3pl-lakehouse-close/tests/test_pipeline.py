import pytest
from fastapi.testclient import TestClient

from lakeclose import feeds
from lakeclose.api import create_app
from lakeclose.pipeline import Lake


@pytest.fixture
def lake(tmp_path):
    return Lake(tmp_path / "lake")


def status_of(state, order, sku):
    return next(r["status"] for r in state["recon"] if r["order_no"] == order and r["sku"] == sku)


def test_monday_is_held_for_each_reason(lake):
    lake.load("monday")
    s = lake.state()
    assert s["status"] == "held"
    assert s["unmapped"] == [feeds.NEW_WMS_CODE]
    assert [q["reason"] for q in s["quarantine"]] == ["cases is not a positive whole number: '3O'"]
    assert status_of(s, "SO-503", "CITRUS-12") == "short shipped"
    assert status_of(s, "SO-506", "ROOT-12") == "shipped, not invoiced"
    assert status_of(s, "SO-507", "CITRUS-12") == "invoiced, not shipped"


def test_mapping_and_corrections_clear_the_week(lake):
    lake.load("monday")
    lake.map_code(feeds.NEW_WMS_CODE, "GINGER-12")
    lake.load("tuesday")
    s = lake.state()
    assert s["status"] == "ready", s["checks"]
    assert s["gap"] == 0 and s["quarantine"] == []


def test_replay_changes_no_silver_row_and_cannot_undo_a_correction(lake):
    lake.load("monday")
    lake.load("tuesday")
    before = lake.state()["recon"]
    for batch in ("tuesday", "monday"):
        run = lake.load(batch)
        assert sum(f["inserted"] + f["updated"] for f in run["feeds"]) == 0
    assert lake.state()["recon"] == before


def test_store_region_change_keeps_history_and_the_order_date_region(lake):
    lake.load("monday")
    lake.load("tuesday")
    s = lake.state()
    rows = [(r["region"], r["valid_to"]) for r in s["stores"] if r["store_code"] == "S04"]
    assert rows == [("Central", "2026-03-09"), ("East", "9999-12-31")]
    assert next(r["region"] for r in s["recon"] if r["order_no"] == "SO-504") == "Central"


def test_tables_are_delta_tables_with_versions(lake):
    lake.load("monday")
    versions = {t["table"]: t["version"] for t in lake.state()["tables"]}
    assert versions["silver.erp"] == 1 and versions["gold.order_recon"] == 0
    assert (lake.root / "gold" / "order_recon" / "_delta_log").is_dir()


def test_api_flow_and_rejections(tmp_path):
    client = TestClient(create_app(tmp_path / "api"))
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").status_code == 200
    assert client.post("/api/load/monday").json()["status"] == "held"
    assert client.post("/api/map", json={"code": "WH-NOPE", "sku": "ROOT-12"}).status_code == 422
    assert client.post("/api/load/friday").status_code == 404
    assert client.post("/api/reset").json()["status"] == "empty"
