import os

import pytest

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="needs PostgreSQL with PostGIS")


@pytest.fixture(scope="module")
def client():
    from farmcheck import db
    from farmcheck.app import app

    db.init()
    return app.test_client()


def verdicts(report):
    return {f["farmer_ref"]: f["verdict"] for f in report["farms"]}


def failed(report, ref):
    farm = next(f for f in report["farms"] if f["farmer_ref"] == ref)
    return {c["code"] for c in farm["checks"] if c["status"] in ("fix", "flag")}


def test_sample_list_verdicts(client):
    report = client.get("/api/lists/sample").get_json()
    expected = {"F-003": {"deforestation"}, "F-004": {"deforestation"}, "F-005": {"precision"},
                "F-006": {"polygon"}, "F-012": {"geometry"}, "F-013": {"area"},
                "F-010": {"overlap"}, "F-011": {"overlap"}}
    for ref, codes in expected.items():
        assert codes <= failed(report, ref), ref
    got = verdicts(report)
    assert got["F-014"] == "needs_fix"
    for ref in ("F-001", "F-002", "F-007", "F-008", "F-009", "F-015", "F-016", "F-017", "F-018"):
        assert got[ref] == "ready", (ref, failed(report, ref))


def test_draft_rules_change_outcomes(client):
    report = client.get("/api/lists/sample?rules=draft").get_json()
    assert verdicts(report)["F-016"] == "flagged"
    assert next(f for f in report["farms"] if f["farmer_ref"] == "F-016")["current_verdict"] == "ready"


def test_trace_export_and_plan(client):
    list_id = client.get("/api/lists/sample").get_json()["id"]
    trace = client.get(f"/api/lists/{list_id}/farms/3").get_json()
    assert trace["verdict"] == "flagged" and any(d["touches"] for d in trace["detections"])
    assert "F-003,flagged" in client.get(f"/api/lists/{list_id}/export.csv").get_data(as_text=True)
    plan = client.get(f"/api/lists/{list_id}/plan").get_json()
    assert plan["with_index"]["scan"] != "Seq Scan" and plan["without_index"]["scan"] == "Seq Scan"


def test_upload_and_refusals(client):
    head = "farmer_ref,country,area_ha,latitude,longitude,polygon\n"
    ok = client.post("/api/lists", json={"csv": head + "=X,CO,1,4.800000,-75.700000,"})
    assert ok.status_code == 201 and ok.get_json()["counts"]["ready"] == 1
    assert "'=X" in client.get(f"/api/lists/{ok.get_json()['id']}/export.csv").get_data(as_text=True)
    assert client.post("/api/lists", json={"csv": "nope"}).status_code == 422
    assert client.post("/api/lists", json=[1]).status_code == 400
    assert client.get("/api/lists/999999").status_code == 404
