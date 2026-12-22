import pytest
from fastapi.testclient import TestClient

from oncoqc.api import app, desk
from oncoqc.extractor import extract
from oncoqc.qc import wilson
from oncoqc.synth import BATCHES, patients

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    desk.reset()


def test_every_extracted_value_points_at_text_that_exists():
    for p in patients():
        docs = {d.doc_id: d for d in p.documents}
        for version in ("current", "candidate"):
            for hit in extract(p, version).values():
                assert docs[hit.doc_id].pages[hit.page - 1][hit.start : hit.end]


def test_sql_counts_match_a_recount_in_python():
    people = [p for p in patients() if p.batch == BATCHES[-1]]
    want = sum(1 for p in people if p.truth.get("stage_group") == getattr(extract(p, "current").get("stage_group"), "value", None))
    got = next(m for m in desk.metrics("current", [BATCHES[-1]]) if m["field"] == "stage_group")
    assert got["correct"] == want


def test_faxed_source_raises_a_drift_alarm_with_retraining_advice():
    stage = next(d for d in desk.drift("current") if d["field"] == "stage_group")
    assert stage["alarm"] and stage["advice"].startswith("Retrain")
    assert stage["points"][-1]["rate"] < stage["baseline"]


def test_candidate_fixes_values_and_is_still_blocked_by_regressions():
    result = desk.compare()
    assert sum(f["fixed"] for f in result["fields"]) > 0
    assert result["regressions"] and result["verdict"].startswith("Do not ship")


def test_export_is_locked_until_critical_discrepancies_are_resolved():
    assert client.get("/api/export.csv").status_code == 409
    assert client.get("/api/export.fhir.json").status_code == 409
    client.post("/api/withhold-open")
    assert client.get("/api/overview").json()["gate"]["status"] == "RELEASE"
    assert client.get("/api/export.csv").status_code == 200
    bundle = client.get("/api/export.fhir.json").json()
    assert bundle["resourceType"] == "Bundle" and bundle["entry"]


def test_review_decisions_change_what_is_released():
    row = next(r for r in desk.discrepancies("current", BATCHES[-1]) if r["kind"] == "Wrong value")
    key = (row["pid"], row["field"])
    value = lambda: {(r["patient"], r["field"]): r["value"] for r in desk.released("current", BATCHES[-1])}.get(key)  # noqa: E731
    for decision, expected in (("extractor_wrong", row["truth"]), ("reference_wrong", row["pred"]), ("withhold", None)):
        assert client.post("/api/decide", json={"id": row["id"], "decision": decision}).status_code == 200
        assert value() == expected


def test_report_states_status_intervals_and_limitations():
    text = client.get("/api/report").text
    assert "HOLD" in text and "95% interval" in text and "## Limitations" in text


def test_bad_input_is_rejected():
    assert client.post("/api/decide", json={"id": 1, "decision": "nope"}).status_code == 422
    assert client.get("/api/overview?batch=1999-01").status_code == 422
    assert client.get("/api/source/999999").status_code == 404


def test_wilson_interval():
    lo, hi = wilson(8, 10)
    assert 0.49 < lo < 0.50 and 0.94 < hi < 0.95
