"""The agent's manifest, the test set file, the check behind the button and the editor's question."""

import csv
import io
import json
from pathlib import Path

import jsonschema
import pytest
from fastapi.testclient import TestClient

from answercheck import agent, data, editor
from answercheck.app import app

client = TestClient(app)
ALL = ["only_sources", "corrected", "folder"]


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def check(fixes):
    return client.post("/api/check", json={"fixes": fixes}).json()


def test_every_combination_has_recorded_answers_and_the_prompt_they_came_from():
    for name, fixes in agent.all_keys().items():
        assert len(data.answers(name)) == 60
        saved = (data.ROOT / "record" / "prompts" / f"{name}.txt").read_text()
        assert agent.instructions(fixes) in saved
        assert ("[S01]" in saved) == ("folder" not in fixes)


def test_the_check_decides_and_the_fixes_move_the_decision_but_not_the_price():
    before, after = check([]), check(ALL)
    assert before["ready"] is False and before["bad_answers"] > after["bad_answers"]
    assert before["decision"].startswith("Not yet")
    assert before["cost"] == after["cost"] and before["cost"]["per_question"] == 12
    assert before["cost"]["month"] == 220 * before["cost"]["questions_per_newsroom"] * 12
    worst = before["worst"]
    flagged = next(s for s in worst["sentences"] if s["verdict"] == "not")
    assert flagged["why"] and flagged["ask"].endswith("?")
    assert before["editor"].startswith("Morgan Tell")


def test_the_agreement_with_the_marks_is_counted():
    trust = check([])["trust"]
    assert trust["sentences"] == 133
    assert trust["agreed"] + len(trust["differences"]) == 133
    assert {"let_through", "good_stopped", "good_to_editor"} <= trust.keys()


def test_only_the_three_fixes_can_be_sent():
    assert client.post("/api/check", json={"fixes": ["rm -rf"]}).status_code == 422
    assert client.post("/api/check", json={"fixes": ALL * 20}).status_code == 422


def test_each_fix_is_a_change_in_the_manifest():
    base = agent.manifest([])
    for fix in ALL:
        assert agent.manifest([fix]) != base
        assert len(agent.manifest([fix])["instructions"]) <= 8000
    assert "items_by_url" in agent.manifest(["folder"])["capabilities"][0]
    setup = client.get("/api/setup").json()
    assert all(f["added"] for f in setup["fixes"])


def test_every_manifest_passes_microsofts_schema():
    schema = json.loads((Path(__file__).parent / "declarative-agent-1.9.schema.json").read_text())
    # The file says draft 4, which would skip its "propertyNames" and "const" rules.
    validator = jsonschema.Draft202012Validator(schema)
    for fixes in agent.all_keys().values():
        validator.validate(agent.manifest(fixes))
    for broken in ({"version": "v9"}, {"extra": 1}, {"capabilities": [{"name": "Nope"}]}):
        assert not validator.is_valid({**agent.manifest([]), **broken})


def test_the_test_set_file_fits_the_import_limits():
    res = client.get("/api/testset.csv")
    assert res.headers["content-type"].startswith("text/csv")
    rows = list(csv.reader(io.StringIO(res.text)))
    assert rows[0] == ["Question", "Expected response"]
    assert 1 <= len(rows) - 1 <= 100
    assert all(len(r) == 2 and 0 < len(r[0]) <= 1000 and r[1] for r in rows[1:])


def test_a_model_question_is_used_only_when_code_accepts_it(monkeypatch):
    sentence, why = "The cap takes effect today.", "No source says which day is today."
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    assert editor.question(sentence, why)["by"] == "rule"
    monkeypatch.setattr(editor, "_complete", lambda prompt: "Which source gives the date this cap starts?")
    assert editor.question(sentence, why)["by"] == "model"
    monkeypatch.setattr(editor, "_complete", lambda prompt: "Did Mayor Smith sign it on May 3?")
    assert editor.question(sentence, why)["by"] == "rule"


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Check this agent" in client.get("/").text


def test_a_wrong_refusal_is_opened_beside_the_article_that_holds_the_answer():
    worst = check(["only_sources", "corrected"])["worst"]
    sentence = worst["sentences"][0]
    assert worst["refused_wrongly"] and sentence["verdict"] == "refused"
    assert sentence["doc"]["title"] == data.docs()[worst["holds"]]["title"]
