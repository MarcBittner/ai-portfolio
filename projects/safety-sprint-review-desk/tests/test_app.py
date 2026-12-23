import pytest
from fastapi.testclient import TestClient

from sprintreview.app import app
from sprintreview.scoring import band, mean_change, proportion_change, rate, severities

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def review(sub, who, score):
    return {"submission": sub, "reviewer": who, "note": "", "scores": dict.fromkeys(("why", "method", "limits", "finish"), score)}


def test_strictness_is_removed():
    reviews = [review("x", "harsh", 3), review("x", "kind", 5), review("y", "harsh", 2), review("y", "kind", 4)]
    severity = severities(reviews)
    assert severity["harsh"] == pytest.approx(-1) and severity["kind"] == pytest.approx(1)
    rating = rate(reviews[:2], severity)
    assert rating["calibrated"] == 4 and not rating["disagree"]


def test_bands_and_verdicts():
    assert [band(4.0), band(3.2), band(3.19)] == ["Strong yes", "Yes", "Not yet"]
    assert proportion_change(10, 100, 12, 100)["verdict"] == "Too close to call"
    assert proportion_change(5, 100, 40, 100)["verdict"] == "Went up"
    assert mean_change([4, 4.1, 3.9] * 10, [3, 3.1, 2.9] * 10)["verdict"] == "Went down"


def test_round_summary_matches_rows():
    body = client.get("/api/round").json()
    rows, summary = body["rows"], body["summary"]
    assert summary["submissions"] == len(rows) == 112
    assert summary["missed"] == sum(r["missed"] for r in rows) > 0
    assert summary["band_changes"] > 0 and summary["disagree"] > 0


def test_adding_a_review_changes_one_row_and_replaces_itself():
    sid = client.get("/api/round").json()["rows"][-1]["id"]
    before = client.get(f"/api/submissions/{sid}").json()
    top = {"why": 5, "method": 5, "limits": 5, "finish": 5, "note": "Rerun it."}
    after = client.post(f"/api/submissions/{sid}/reviews", json=top).json()
    expected = (before["calibrated"] * len(before["reviews"]) + 5) / (len(before["reviews"]) + 1)
    assert after["calibrated"] == pytest.approx(expected, abs=0.02)
    assert "Reviewer note: Rerun it." in after["feedback"]
    again = client.post(f"/api/submissions/{sid}/reviews", json=top).json()
    assert len(again["reviews"]) == len(before["reviews"]) + 1
    assert client.post(f"/api/submissions/{sid}/reviews", json=dict(top, why=6)).status_code == 422
    assert client.get("/api/submissions/nope").status_code == 404


def test_problem_becomes_ready_when_complete():
    stuck = next(p for p in client.get("/api/problems").json() if p["id"] == "p4")
    assert not stuck["ready"] and stuck["missing"] == ["First experiment"]
    body = {k: stuck[k] or "Prompt ten models to underperform." for k in ("why", "first", "done", "compute")}
    assert client.put("/api/problems/p4", json=body).json()["ready"]


def test_compare_and_page():
    assert client.get("/api/compare").json()["measures"][0]["name"] == "Share rated strong yes"
    assert "Safety sprint review desk" in client.get("/").text
    assert client.get("/health").json() == {"status": "ok"}
