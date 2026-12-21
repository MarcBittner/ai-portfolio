import pytest
from fastapi.testclient import TestClient

from coverage_lineage import contract, pipeline
from coverage_lineage.api import app

client = TestClient(app)


def test_bad_records_are_rejected_with_reasons():
    db = pipeline.run()
    rules = {r["rule"] for r in pipeline.quality_summary(db)["by_rule"]}
    assert {"limit_positive", "period_valid", "code_mapped"} <= rules
    assert pipeline.quality_summary(db)["rejected"] == 3


def test_reference_data_is_effective_dated():
    early = {r["policy_id"] + r["coverage_type"] for r in pipeline.coverage_rows(pipeline.run())}
    late = {r["coverage_type"] for r in pipeline.coverage_rows(pipeline.run("2026-06-01"))}
    assert "C-5500COMMERCIAL_PROPERTY" in early
    assert "BUSINESS_PERSONAL_PROPERTY" in late


def test_every_published_value_traces_to_source():
    db = pipeline.run()
    for r in pipeline.coverage_rows(db):
        t = pipeline.trace(db, r["id"])
        assert len(t["source"]["sha256"]) == 64
        assert {"policy_id", "limit_usd", "coverage_type", "effective"} <= {x["field"] for x in t["lineage"]}


def test_acord_numbers_and_dates_normalised():
    db = pipeline.run()
    row = next(r for r in pipeline.coverage_rows(db) if r["policy_id"] == "C-5500" and r["limit_usd"] == 1_000_000)
    assert row["effective"] == "2026-04-01"
    assert row["deductible_usd"] == 1000.0


def test_contract_rejects_nonpositive_limit():
    row = {"id": 1, "policy_id": "x", "insured": "y", "coverage_type": "z", "limit_usd": 0, "deductible_usd": None,
           "effective": "2026-01-01", "expires": "2027-01-01", "ref_version": 1, "source": "s", "line": 1}
    with pytest.raises(ValueError):
        contract.to_contract(row)


def test_contract_diff_classifies():
    base = {k: {"type": v.get("type", "number"), "required": True} for k, v in
            contract.CoverageV1.model_json_schema()["properties"].items()}
    assert contract.diff(base)["verdict"] == "identical"
    assert contract.diff({**base, "x": {"type": "string", "required": False}})["verdict"] == "compatible"
    gone = {k: v for k, v in base.items() if k != "limit_usd"}
    assert contract.diff(gone)["verdict"] == "breaking"


def test_api_flow():
    assert client.get("/health").status_code == 200
    items = client.get("/api/coverage").json()["items"]
    assert items and items[0]["source_ref"]
    assert client.get(f"/api/trace/{items[0]['coverage_id']}").json()["lineage"]
    assert client.get("/api/trace/9999").status_code == 404
    assert client.get("/").status_code == 200
