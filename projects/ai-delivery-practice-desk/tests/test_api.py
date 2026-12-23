import pytest
from fastapi.testclient import TestClient

from practicedesk import standards, trials
from practicedesk.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def overview():
    return client.get("/api/overview").json()


def team(team_id):
    return next(t for t in overview()["teams"] if t["id"] == team_id)


def test_health_and_page():
    assert client.get("/health").json() == {"status": "ok"}
    assert "AI delivery practice desk" in client.get("/").text


def test_every_assistant_file_round_trips():
    rules = standards.seed_rules()
    for tool in standards.TOOLS:
        assert standards.check(rules, tool, standards.render(rules, tool))["on_standard"]


def test_drift_is_named_and_generation_fixes_it():
    kinds = {(f["rule"], f["kind"]) for f in team("app")["findings"]}
    assert kinds == {("R3", "outdated"), ("R5", "missing"), ("local", "local")}
    assert client.post("/api/teams/app/generate").json()["on_standard"]


def test_local_rewording_is_flagged():
    content = team("video")["content"].replace("named engineer", "bot")
    result = client.post("/api/teams/video/check", json={"content": content}).json()
    assert [(f["rule"], f["kind"]) for f in result["findings"]] == [("R2", "altered")]


def test_publishing_a_rule_makes_files_outdated():
    client.put("/api/rules/R5", json={"text": "Two people review every agent change."})
    assert [f["kind"] for f in team("video")["findings"]] == ["outdated"]
    assert team("pmo")["required"] == 4


def test_spec_gate_blocks_until_criteria_exist():
    assert client.post("/api/items/W-101/advance", json={}).json()["moved"] is False
    spec = "AC1: replay starts within 1 second\nAC2: replay hides blacked-out games"
    assert client.post("/api/items/W-101/advance", json={"spec": spec}).json()["stage"] == "plan"


def test_build_gate_needs_tests_and_budget():
    result = client.post("/api/items/W-103/advance", json={"tests": 3}).json()
    assert [c["ok"] for c in result["checks"]] == [True, False]
    assert result["moved"] is False


def test_author_cannot_review_own_change():
    assert client.post("/api/items/W-104/advance", json={"reviewer": "omar"}).json()["moved"] is False
    assert client.post("/api/items/W-104/advance", json={"reviewer": "Lena"}).json()["stage"] == "released"


def test_trial_decisions_per_class():
    decisions = {c["name"]: c["decision"] for c in overview()["candidates"]}
    assert decisions == {
        "Pull request review agent": "Adopt",
        "Spec drafting assistant": "Hold",
        "Autonomous ticket closer": "Drop",
        "Test generator plugin": "Hold",
        "Meeting-to-risk-log agent": "Adopt",
    }


def test_hard_gate_beats_any_weighting():
    closer = {"scores": {"quality": 100, "time": 100, "cost": 100, "fit": 100}, "tasks": 99, "gates": {"x": False}}
    assert trials.decide(closer, trials.DEFAULT_WEIGHTS)[1] == "Drop"


def test_report_draft_and_approval():
    draft = client.get("/api/projects/APP/draft").json()["text"]
    assert "At risk" in draft and "Likely 9 weeks" in draft and "[board APP" in draft
    client.post("/api/projects/APP/approve", json={"text": draft, "approver": "Jo"})
    assert next(p for p in overview()["projects"] if p["code"] == "APP")["approved_report"]["approver"] == "Jo"


def test_unknown_ids_are_404():
    assert client.get("/api/projects/NOPE/draft").status_code == 404
    assert client.post("/api/teams/nope/generate").status_code == 404
