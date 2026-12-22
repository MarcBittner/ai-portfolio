import re

import pytest
from fastapi.testclient import TestClient

from margin import api, db


@pytest.fixture
def client():
    with TestClient(api.app) as c:
        c.post("/api/reset")
        yield c


def close(client):
    return client.get("/api/report").json()["close"]


def differences(client):
    return {(r["month"], r["category"]): float(r["difference"]) for r in close(client)["reconciliation"] if float(r["difference"])}


def test_the_three_faults_show_as_differences_against_the_ledger(client):
    assert differences(client) == {
        ("Oct 2026", "expense"): -7000,
        ("Nov 2026", "labor"): 47500,
        ("Nov 2026", "revenue"): -18500,
    }
    assert [e["kind"] for e in close(client)["exceptions"]] == ["duplicate_batch", "manual_accrual", "unknown_code"]
    assert close(client)["refresh"]["unmatched_rows"] == 2


def test_fixes_change_the_report_only_after_a_refresh_and_then_it_ties(client):
    for e in close(client)["exceptions"]:
        assert client.post("/api/fix", json=e).status_code == 200
        assert client.post("/api/fix", json=e).status_code == 409
    assert len(differences(client)) == 3
    client.post("/api/refresh")
    assert differences(client) == {}
    assert close(client)["exceptions"] == []


def test_project_measures(client):
    lidar = client.get("/api/report").json()["projects"][0]
    assert float(lidar["revenue"]) == 228000
    assert float(lidar["total_cost"]) == 171000
    assert float(lidar["margin_pct"]) == 0.25
    assert float(lidar["estimate_at_completion"]) == pytest.approx(171000 / 0.55, abs=0.01)


def test_row_level_security_limits_a_practice_lead_in_the_database(client):
    seen = client.get("/api/report?practice=Geospatial").json()
    assert [p["project_code"] for p in seen["projects"]] == ["WP-2101", "WP-2103"]
    assert seen["close"] is None
    assert client.get("/api/projects/WP-2104?practice=Geospatial").status_code == 404
    with db.connect() as conn:
        db.as_reader(conn, "Geospatial")
        total = conn.execute("SELECT count(DISTINCT project_key) AS n FROM model.fact_project_finance").fetchone()
        assert total["n"] == 2
    assert client.get("/api/report?practice=Nobody").status_code == 422


def test_model_files_name_only_columns_that_exist_in_the_database(client):
    with db.connect() as conn:
        rows = conn.execute("SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = 'model'")
        columns = {(r["table_name"], r["column_name"]) for r in rows}
    for path in api.MODEL_DIR.rglob("*.tmdl"):
        text = path.read_text()
        if path.parent.name == "tables":
            for column in re.findall(r"sourceColumn: (\w+)", text):
                assert (path.stem, column) in columns
        for ref in re.findall(r"(?:dim|fact)_\w+\[\w+\]", text):
            assert tuple(ref[:-1].split("[")) in columns
    assert len(client.get("/api/measures").json()) == 9
