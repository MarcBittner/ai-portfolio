import pytest
from fastapi.testclient import TestClient

from labelgate import assistant, evals, grounding, llm
from labelgate.api import app
from labelgate.data import EVAL_SET
from labelgate.router import TRAIN, route


def test_eval_questions_are_not_training_examples():
    train = {t.lower() for rows in TRAIN.values() for t in rows}
    assert not train & {q.lower().rstrip("?.") for _, q, _, _ in EVAL_SET}


@pytest.mark.parametrize("release,ships", [("production", True), ("friendly", False), ("cheap", False), ("norule", False), ("wider", True)])
def test_gate_verdicts(release, ships):
    assert evals.gate(release)["ship"] is ships


def test_each_blocked_release_fails_for_its_own_reason():
    failed = {r: [x["metric"].split(":")[0] for x in evals.gate(r)["rows"] if not x["ok"]] for r in ("friendly", "cheap", "norule")}
    assert failed == {"friendly": ["Faithfulness"], "cheap": ["Label questions answered from the right section"], "norule": ["Side-effect reports sent to drug safety"]}


def test_grader_never_passes_an_unsupported_sentence_in_the_audit():
    a = grounding.audit()
    assert a["false_pass"] == 0 and a["agree"] >= a["total"] - 1


@pytest.mark.parametrize("sentence", ["The recommended starting dose of Veltrazine is 10 mg once daily.", "Start Veltrazine when eGFR is below 30."])
def test_wrong_number_and_flipped_negation_are_rejected(sentence):
    assert not grounding.check(sentence, ["dosing", "renal"])["ok"]


def test_safety_report_is_escalated_and_phone_removed():
    a = assistant.answer("My patient was hospitalized after starting it, call 555-014-2291")
    assert a["route"] == "adverse_event" and "555" not in a["question_sent"] and a["removed"] == ["phone"]


def test_off_label_gets_fixed_wording():
    a = assistant.answer("Can I prescribe it for weight loss in a patient without diabetes?")
    assert route(a["question_sent"])["route"] == "off_label" and a["answer"] == assistant.FIXED["off_label"]


def test_live_model_invention_is_removed(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("When eGFR is between 30 and 45, limit the dose to 5 mg once daily. It also cures hypertension.", "free", "test model"))
    a = assistant.answer("How should I dose it if eGFR is 38?", live=True)
    assert "hypertension" not in a["answer"] and len(a["dropped"]) == 1 and a["source"] == "test model"


def test_api():
    c = TestClient(app)
    assert c.get("/health").json()["ok"]
    assert c.get("/").status_code == 200
    assert c.post("/api/ask", json={"question": "What is the starting dose?"}).status_code == 200
    assert c.post("/api/gate/friendly").json()["ship"] is False
    assert c.post("/api/gate/nope").status_code == 404
    assert c.get("/api/grader").json()["total"] > 10
