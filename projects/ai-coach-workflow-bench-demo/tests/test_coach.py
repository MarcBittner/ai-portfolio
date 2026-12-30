from fastapi.testclient import TestClient

from coachbench import coach
from coachbench.api import app
from coachbench.data import TEAMS

client = TestClient(app)


def kinds(team):
    return [r["kind"] for r in coach.map_workflow(TEAMS[team]["steps"])["rows"]]


def test_map_keeps_judgment_and_sending_with_people():
    assert kinds("sales") == ["agent", "draft", "draft", "person", "approve"]
    assert kinds("hr") == ["draft", "agent", "draft", "draft", "person"]
    assert kinds("finance") == ["agent", "agent", "draft", "person", "person"]


def test_sensitive_step_is_never_left_to_an_agent():
    row = coach.classify("Pull each salary into the sheet")
    assert row["kind"] == "draft" and row["sensitive"]


def test_setup_forbids_the_person_steps_and_waits_before_sending():
    s = TEAMS["sales"]
    text = coach.setup("claude", s["goal"], s["steps"])["instructions"]
    never = text.split("What you never do:")[1]
    assert "Decide which deals" in never and "Decide which deals" not in text.split("What you never do:")[0]
    assert "wait for a yes: Send the review" in text


def test_prompt_check_finds_what_is_missing_and_rewrites():
    weak = coach.check_prompt("help with the report")
    assert weak["score"] == 0 and "do not guess" in weak["rewrite"]
    strong = coach.check_prompt("Summarize the attached notes for my manager as five bullets. Do not guess.")
    assert strong["score"] == 5 and coach.check_prompt(weak["rewrite"])["score"] == 5


def test_session_is_an_hour_and_the_api_refuses_empty_work():
    s = TEAMS["hr"]
    body = {"tool": "copilot", "goal": s["goal"], "steps": s["steps"]}
    assert client.post("/api/session", json=body).json()["minutes"] == 60
    assert client.post("/api/map", json={"steps": []}).status_code == 422
    assert client.post("/api/map", json={"steps": ["  "]}).json()["rows"] == []
    assert client.post("/api/session", json={**body, "steps": ["  "]}).json()["blocks"] == []
