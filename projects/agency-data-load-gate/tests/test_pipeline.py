import json
from pathlib import Path

from fastapi.testclient import TestClient

from loadgate import pipeline
from loadgate.api import app

client = TestClient(app)


def test_march_publishes_and_quarantines_three_rows():
    result = pipeline.run("march")
    assert result["status"] == "published"
    assert [q["reason"] for q in result["quarantine"]] == ["score is empty", "facility_id not in the registry", "duplicate inspection_id"]
    assert sum(f["inspections"] for f in result["features"]) == 117


def test_april_is_held_until_the_mapping_is_applied():
    held = pipeline.run("april")
    assert held["status"] == "held"
    assert held["drift"]["proposed_mapping"] == {"site_ref": "facility_id", "viol_count": "violations"}
    assert held["features"] == []
    assert pipeline.run("april", apply_mapping=True)["status"] == "published"


def test_may_is_held_until_a_named_person_gives_a_reason():
    assert pipeline.run("may")["status"] == "held"
    assert pipeline.run("may", released_by="A. Lee")["status"] == "held"
    released = pipeline.run("may", released_by="A. Lee", reason="vendor confirmed, rows to be resent")
    assert released["status"] == "published"
    assert any("released by A. Lee" in line for line in released["audit"])
    reasons = {q["reason"] for q in released["quarantine"]}
    assert {"score outside 0 to 100", "score is not a number", "facility is closed in the registry"} <= reasons


def test_lineage_lines_add_up_to_the_feature_row():
    row = pipeline.run("march")["features"][0]
    lines = pipeline.lineage("march", row["facility_id"])
    assert len(lines) == row["inspections"]
    assert sum(int(x["violations"]) for x in lines) == row["violations"]


def test_published_notes_carry_no_contact_details():
    notes = pipeline.run("march")["notes"]
    text = " ".join(n["text"] for n in notes)
    assert "555-" not in text and "@" not in text and "Ortiz" not in text
    assert "47 F. Follow up" in notes[0]["text"]
    assert notes[0]["follow_up_days"] == 14


def test_orchestration_definition_matches_the_stages():
    definition = json.loads((Path(__file__).parent.parent / "azure" / "adf-pipeline.json").read_text())
    assert [a["name"] for a in definition["properties"]["activities"]] == pipeline.STAGES


def test_api_refuses_a_download_of_a_held_delivery():
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/api/features.csv", params={"delivery": "april"}).status_code == 409
    csv = client.get("/api/features.csv", params={"delivery": "march"}).text
    assert csv.startswith("facility_id,inspections,mean_score")
    assert client.post("/api/runs", json={"delivery": "june"}).status_code == 404
