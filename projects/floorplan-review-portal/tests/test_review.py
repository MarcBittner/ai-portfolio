from fastapi.testclient import TestClient

from floorplan_review.api import app
from floorplan_review.drawing import from_dxf, to_dxf
from floorplan_review.review import findings_for, key_verdict
from floorplan_review.tasks import BY_ID, TASKS

client = TestClient(app)


def test_dxf_round_trip_keeps_geometry():
    for t in TASKS:
        for sol in (t.a, t.b):
            assert from_dxf(to_dxf(sol)) == sol


def test_checks_catch_the_planted_flaws():
    def ids(task, side):
        return {f["id"] for f in findings_for(BY_ID[task], side)}

    assert "turning-space:Bathroom" in ids("accessible-suite", "b")
    assert "through-bedroom:Bedroom 2" in ids("laneway-house", "a")
    assert "through-bedroom:Bedroom 2" not in ids("laneway-house", "b")


def test_windowless_bathroom_is_a_false_alarm():
    t = BY_ID["laneway-house"]
    f = next(f for f in findings_for(t, "b") if f["id"] == "no-window:Bathroom")
    assert key_verdict(f, t) == "false_alarm"


def test_no_solution_has_overlapping_or_unreachable_rooms():
    for t in TASKS:
        for side in ("a", "b"):
            assert not [f for f in findings_for(t, side) if f["rule"] in ("overlap", "unreachable")]


def review_body(task):
    rating = {"fit": 3, "code": 3, "completeness": 3, "usability": "usable with edits"}
    triage = {f"{s}/{f['id']}": key_verdict(f, task) for s in ("a", "b") for f in findings_for(task, s)}
    return {"ratings": {"a": rating, "b": rating}, "first_preference": "a", "preferred": task.preferred,
            "summary": "Bedroom reached only through another bedroom.", "triage": triage}


def test_review_scores_and_exports_pdf():
    t = BY_ID["laneway-house"]
    result = client.post(f"/api/tasks/{t.id}/review", json=review_body(t)).json()
    assert result["agreed"] == result["total"] > 0 and result["preference_agrees"]
    pdf = client.post(f"/api/tasks/{t.id}/review.pdf", json=review_body(t))
    assert pdf.content.startswith(b"%PDF")
    assert client.get(f"/api/tasks/{t.id}/solutions/a.pdf").content.startswith(b"%PDF")


def test_uploaded_dxf_is_checked_and_junk_is_refused():
    url = "/api/tasks/laneway-house/check-dxf"
    dxf = client.get("/api/tasks/laneway-house/solutions/a.dxf").content
    assert client.post(url, content=dxf).json()["rooms"] == 5
    assert client.post(url, content=b"hello").status_code == 422
    assert client.post(url, content=b"0" * 300_000).status_code == 413
