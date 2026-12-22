from fastapi.testclient import TestClient

from dialogstudio.agent import render
from dialogstudio.api import app
from dialogstudio.nlu import evaluate
from dialogstudio.testing import run_suite

client = TestClient(app)


def say(turns, **kw):
    return client.post("/api/converse", json={"turns": turns, **kw}).json()


def test_revised_version_passes_every_scripted_conversation():
    result = run_suite("v2")
    assert [r for r in result["results"] if not r["passed"]] == []


def test_first_draft_skips_confirmation_and_safety_question():
    failed = {r["name"] for r in run_suite("v1")["results"] if not r["passed"]}
    assert {"Reading is confirmed before it is saved", "Outage asks about medical equipment first"} <= failed


def test_held_out_phrasings_are_mostly_understood():
    result = evaluate()
    assert result["correct"] / result["total"] >= 0.8
    assert all(p["correct"] >= 2 for p in result["per_intent"].values())


def test_outage_with_medical_equipment_is_urgent():
    handoff = say(["the power is out", "yes", "LS6 3QS", "yes"])["handoff"]
    assert (handoff["queue"], handoff["priority"], handoff["collected"]["postcode"]) == ("outage-priority", "urgent", "LS6 3QS")


def test_channels_shape_the_same_turn():
    assert render("voice", ["Pay £142.60 on 204815?"], ["yes"])["text"] == "Pay 142 pounds 60 on 2 0 4 8 1 5?"
    sms = render("sms", ["word " * 60], ["yes", "no"])
    assert sms["segments"] == 2 and all(len(s) <= 160 for s in sms["text"].split("\n"))


def test_page_and_prompt():
    assert "Dialog flow design studio" in client.get("/").text
    assert "repeat it back" in client.get("/api/prompt?version=v2").text
    assert "(none yet)" in client.get("/api/prompt?version=v1").text
    assert client.get("/api/design.md").text.startswith("# Conversation design")
