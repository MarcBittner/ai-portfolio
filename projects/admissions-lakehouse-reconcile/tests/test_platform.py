import pytest
from fastapi.testclient import TestClient

from adm_lake.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def differing():
    return {(r["table"], p["site"], p["month"]) for r in client.get("/api/migration").json() for p in r["differing"]}


def run(fault="none"):
    return client.post("/api/loads/run", json={"fault": fault}).json()


def next_day():
    return client.post("/api/loads/next-day").json()


def test_three_copy_faults_are_found_and_reload_clears_them():
    found = differing()
    assert ("ticket", "Harbour", "2026-11") in found
    assert ("pos_sale", "Pier", "2026-10") in found
    assert {("pos_sale", s, "2026-11") for s in ("Boulevard", "Harbour", "Pier", "Summit")} <= found
    assert len(found) == 6
    rows = client.get("/api/migration/rows", params={"table": "pos_sale", "site": "Pier", "month": "2026-10"}).json()
    assert rows["only_in_new"] and not rows["only_in_old"]
    assert all(r["matches"] for r in client.post("/api/migration/reload").json())


def test_unknown_table_is_refused():
    assert client.get("/api/migration/rows", params={"table": "x", "site": "Pier", "month": "2026-10"}).status_code == 404


def test_incremental_load_moves_only_new_and_changed_rows():
    first = client.get("/api/loads").json()
    waiting = sum(s["waiting"] for s in next_day()["sources"])
    after = run()
    assert after["run"]["status"] == "Succeeded"
    assert sum(a["rows_moved"] for a in after["activities"] if a["name"].startswith("Copy")) == waiting
    assert waiting < sum(s["rows"] for s in first["sources"]) / 20
    assert all(s["waiting"] == 0 and s["days_behind"] == 0 for s in after["sources"])


def test_refunds_update_rows_instead_of_adding_them():
    before = next(s for s in client.get("/api/loads").json()["sources"] if s["source"] == "ticket")
    waiting = next(s for s in next_day()["sources"] if s["source"] == "ticket")["waiting"]
    after = next(s for s in run()["sources"] if s["source"] == "ticket")
    assert after["rows"] == before["rows"] + waiting - 2


def test_repeat_run_moves_nothing():
    again = run()
    assert again["run"]["status"] == "Succeeded"
    assert sum(a["rows_moved"] for a in again["activities"]) == 0


@pytest.mark.parametrize("fault,activity,attempts", [("ticketing_down", "Copy_Tickets", 3), ("pos_empty", "Check_Day_Arrived", 1)])
def test_failed_load_alerts_and_keeps_the_watermark(fault, activity, attempts):
    before = next_day()
    after = run(fault)
    failed = next(a for a in after["activities"] if a["status"] == "Failed")
    assert (failed["name"], failed["attempts"]) == (activity, attempts)
    assert after["alerts"][0]["activity"] == activity
    assert [s["watermark"] for s in after["sources"]] == [s["watermark"] for s in before["sources"]]
    assert all(s["days_behind"] == 1 for s in after["sources"])
    assert run()["run"]["status"] == "Succeeded"


def test_per_cap_matches_the_silver_rows():
    from adm_lake.api import store

    for row in client.get("/api/report").json()["rows"]:
        guests, spend = store.db.execute(
            "SELECT (SELECT SUM(guests) FROM silver.ticket WHERE site = $s AND STRFTIME(business_date, '%Y-%m') = $m),"
            " (SELECT SUM(amount) FROM silver.pos_sale WHERE site = $s AND STRFTIME(business_date, '%Y-%m') = $m)",
            {"s": row["site"], "m": row["month"]},
        ).fetchone()
        assert row["attendance"] == guests
        assert row["per_cap"] == pytest.approx(float(spend) / guests, abs=0.006)
