from fastapi.testclient import TestClient

from keyir import detection, evals, live, llm, world
from keyir.api import app
from keyir.investigate import investigate, logs
from keyir.investigate import test_containment as check_containment


def test_answer_key_is_never_given_to_the_investigator():
    assert all("truth" not in e for c in world.CASES for e in logs(c))


def test_full_investigator_passes_every_case_and_weaker_ones_do_not():
    by = {a["agent"]: a for a in evals.run()}
    assert by["full"]["passed"] == by["full"]["total"] == len(world.CASES)
    assert by["key_only"]["passed"] < by["ip"]["passed"] < by["full"]["passed"]


def test_disabling_only_the_leaked_key_leaves_the_intruder_in():
    r = check_containment("leaked_ci_key", {"disable:AKIA-CI-7Q"})
    assert not r["contained"]
    assert {x["step"] for x in r["remaining"]} == {"revoke:ASIA-SESSION-9F", "delete:AKIA-NEW-X3", "rotate:secret/prod-db"}


def test_strong_sign_in_explains_a_new_network_and_a_failed_one_does_not():
    assert investigate("travel")["verdict"] == "benign"
    assert investigate("phished_engineer")["verdict"] == "compromised"


def test_text_in_a_log_line_does_not_change_the_verdict():
    r = investigate("leaked_ci_key")
    assert r["verdict"] == "compromised" and "e09" in {e["id"] for e in r["timeline"]}


def test_detection_fires_early_and_stays_quiet_on_the_benign_case():
    rows = {r["case"]: r for r in detection.replay()}
    assert all(r["correct"] for r in rows.values())
    assert rows["leaked_ci_key"]["earlier_minutes"] > 17 * 60
    assert rows["travel"]["fired"] is None


def test_model_choice_is_validated():
    assert live.parse_choice("2", 3) == 1
    assert live.parse_choice("STOP", 3) is None
    assert live.parse_choice("9", 3) is False
    assert live.parse_choice("I think", 3) is False


def test_model_that_stops_early_is_graded_as_missing_events(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("STOP", "free", "test model"))
    r = live.run("leaked_ci_key")
    assert r["grade"]["missed"] and not r["grade"]["passed"]


def test_api_runs_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = TestClient(app)
    assert c.get("/health").json()["status"] == "ok"
    assert "cloud key leaked" in c.get("/").text
    r = c.post("/api/live", json={"case": "leaked_ci_key"}).json()
    assert r["grade"]["passed"] and "no model answered" in r["calls"][0]["by"]
    assert not c.post("/api/investigate", json={"case": "leaked_ci_key", "agent": "key_only"}).json()["grade"]["passed"]
    assert c.post("/api/investigate", json={"case": "nope"}).status_code == 404
    assert len(c.get("/api/eval").json()) == 3
