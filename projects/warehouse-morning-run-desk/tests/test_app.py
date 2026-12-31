import pytest
from fastapi.testclient import TestClient

from morningrun import governance, pipeline
from morningrun.app import app

client = TestClient(app)


def test_normal_night_refreshes_the_report():
    out = pipeline.run("none")
    assert not out["failed"] and not out["held"]
    assert out["report"].startswith("refreshed")


@pytest.mark.parametrize("fault,task", [("short", "sync_price_list"), ("stale", "sync_erp_orders"),
                                        ("auth", "sync_crm_accounts"), ("rename", "stg_prices"),
                                        ("dupes", "stg_orders")])
def test_each_fault_stops_its_task_and_holds_the_report(fault, task):
    out = pipeline.run(fault)
    assert out["failed"] == [task]
    assert "powerbi_refresh" in out["held"]
    assert out["report"].startswith("held")
    assert out["alerts"][0]["owner"]


def test_only_the_matching_fix_recovers():
    for fault, spec in pipeline.FAULTS.items():
        if spec["fix"]:
            for fix in pipeline.FIXES:
                assert pipeline.recover(fault, fix)["recovered"] is (fix == spec["fix"]), (fault, fix)


def test_a_passing_blip_retries_and_succeeds():
    crm = next(t for t in pipeline.run("blip")["tasks"] if t["id"] == "sync_crm_accounts")
    assert (crm["state"], crm["attempts"]) == ("success", 2)


def test_recovery_clears_only_the_failed_branch():
    out = pipeline.recover("short", "full_resync")
    assert out["cleared"] == ["sync_price_list", "stg_prices", "fct_margin", "powerbi_refresh"]


def test_row_level_security_and_masking():
    west = governance.query("sales_west", "fct_margin")
    assert 0 < west["visible"] < west["total"]
    i = west["columns"].index("region")
    assert {r[i] for r in west["rows"]} == {"west"}
    assert {r[west["columns"].index("margin")] for r in west["rows"]} == {None}
    assert governance.query("analyst", "fct_margin")["visible"] == west["total"]
    assert not governance.query("sales_west", "raw_orders")["allowed"]


def test_grants_over_least_privilege_are_refused():
    assert governance.review_grant("sales_west", "stg_orders", "select")["verdict"] == "refuse"
    assert governance.review_grant("analyst", "fct_margin", "update")["verdict"] == "refuse"
    assert governance.review_grant("svc_powerbi", "stg_orders", "select")["verdict"] == "refuse"
    assert governance.review_grant("analyst", "raw_orders", "select")["verdict"] == "approve"


def test_release_gate():
    assert governance.release("add_sku_band")["promote"]
    for change in ("join_history", "rename_margin"):
        assert not governance.release(change)["promote"]


def test_api_and_bad_input():
    assert client.get("/health").json() == {"ok": True}
    assert "Guided tour" in client.get("/").text
    assert client.post("/api/run", json={"fault": "short"}).json()["failed"] == ["sync_price_list"]
    assert client.post("/api/run", json={"fault": "x"}).status_code == 422
    note = client.post("/api/runbook", json={"fault": "short", "fix": "full_resync"}).text
    assert "Recovered" in note and "| fct_margin |" in note
