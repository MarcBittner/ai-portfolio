from fastapi.testclient import TestClient

from ncrdesk.app import app, desk

client = TestClient(app)


def test_bad_records_are_held_back_with_reasons():
    problems = sorted(desk.rejected.problem)
    assert problems == ["Duplicate record number", "No description", "Part number not in PLM",
                        "Revision not released in PLM"]


def test_planted_shift_ranks_first_and_points_at_the_revision():
    top = desk.issues()[0]
    assert top["risk"] == "Rising" and top["part"] == "BRK-2041"
    suspects = {s["field"]: s["value"] for s in desk.issue(top["id"])["suspects"]}
    assert suspects["Revision"] == "C" and suspects["Station"] == "Drill cell 2"


def test_steady_issues_are_not_called_rising():
    assert [i["risk"] for i in desk.issues()].count("Rising") == 1


def test_similar_finds_the_matching_corrective_action():
    hit = client.post("/api/similar", json={"text": "crimp failed the pull test"}).json()[0]
    assert "Recalibrated" in hit["corrective_action"]


def test_unrelated_text_returns_nothing():
    assert client.post("/api/similar", json={"text": "invoice payment overdue"}).json() == []


def test_report_cites_records_and_export_is_clean():
    top = desk.issues()[0]["id"]
    report = client.get(f"/api/issues/{top}/report").text
    assert "NCR-" in report and "to be confirmed" in report
    header = client.get("/api/export.csv").text.splitlines()[0]
    assert "issue" in header and "group" not in header.split(",")
    assert client.get("/api/issues/99").status_code == 404
