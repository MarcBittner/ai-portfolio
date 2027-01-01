import json

import httpx
import pytest
from fastapi.testclient import TestClient

from fabroadmap import note
from fabroadmap.main import app

web = TestClient(app, raise_server_exceptions=False)
STOP = {"type": "pause", "item": "Chamber report for run-to-run control"}


def look(changes=(), **more):
    return web.post("/api/look", json={"changes": list(changes), **more})


def test_health_and_the_first_screen():
    assert web.get("/health").json() == {"ok": True}
    seen = look().json()
    assert len(seen["items"]) == 8 and seen["busiest"]["name"] == "C++ senior"
    assert sum(i["status"] == "on track" for i in seen["items"]) == 4


def test_applying_the_advice_gives_the_money_it_named():
    advice = web.post("/api/advice", json={}).json()["advice"]
    seen = look([s["change"] for s in advice["steps"]]).json()
    assert seen["loss"] == pytest.approx(advice["after"]) and seen["base_loss"] == pytest.approx(advice["before"])


def test_a_failed_validation_turns_the_advice_on_ai_around():
    etch = "Etch endpoint model"
    first = web.post("/api/advice", json={}).json()
    assert next(r for r in first["ai"]["rows"] if r["item"] == etch)["gain"] < 0
    done = [s["change"] for s in first["advice"]["steps"]] + [{"type": "fail", "item": etch, "days": 8}]
    then = web.post("/api/advice", json={"changes": done}).json()
    assert next(r for r in then["ai"]["rows"] if r["item"] == etch)["gain"] > 0
    assert {"type": "ai", "item": etch, "on": True} in [s["change"] for s in then["advice"]["steps"]]


def test_tables_come_back_as_they_went_out():
    out = web.post("/api/export", json={"changes": [STOP]}).json()
    back = web.post("/api/import", json={**out, "freezes": [6, 12]})
    assert back.status_code == 200
    assert look(plan=back.json()["plan"]).json()["loss"] == look([STOP]).json()["loss"]


@pytest.mark.parametrize(("table", "old", "new", "words"), [
    ("roadmap", "C++ senior,4", "Nobody,4", "Nobody is not in the team"),
    ("roadmap", "Port to C++,C++ senior,4", "Port to C++,C++ senior,many", "line 2: days_left must be a number"),
    ("roadmap", "Validate,Data scientist B,3", "Validate,Data scientist A,3", "may not have built it"),
    ("roadmap", "item,kind", "thing,kind", "column item is missing"),
    ("roadmap", "fix for version 7 sites,Installed base,1,200", "fix for version 7 sites,Installed base,1,201", None),
    ("team", "C++ senior,Engineer,5,2", "C++ senior,Engineer,9,2", "days_a_week must be from 0 to 5"),
    ("history", "Prototype,no", "Prototype,maybe", "ai must be yes or no"),
])
def test_a_wrong_table_names_the_line(table, old, new, words):
    tables = web.post("/api/export", json={}).json()
    assert old in tables[table]
    tables[table] = tables[table].replace(old, new, 1)
    r = web.post("/api/import", json={**tables, "freezes": [6, 12]})
    assert r.status_code == 422
    assert (words or 'miss_cost_k is not the same') in r.json()["error"]


def test_empty_history_means_as_planned():
    tables = web.post("/api/export", json={}).json() | {"history": ""}
    plan = web.post("/api/import", json={**tables, "freezes": [6, 12]}).json()["plan"]
    assert {i["chance"] for i in look(plan=plan).json()["items"]} <= {0, 1}


@pytest.mark.parametrize("body", [{"changes": [{"type": "x"}]}, {"changes": [STOP] * 101}, {"plan": {}}, {"plan": {"items": 3}},
                                  {"changes": [{"type": ["pause"]}]}, {"most": 99}, {"changes": [{"type": "pause", "item": ["a"]}]},
                                  {"changes": [{"type": "cost", "item": STOP["item"], "cost": True}]}])
@pytest.mark.parametrize("path", ["/api/look", "/api/advice", "/api/note", "/api/export"])
def test_wrong_input_is_answered_in_words(path, body):
    if path != "/api/advice" and "most" in body:
        body = {"most": "x"}
    r = web.post(path, json=body)
    assert r.status_code == 422 and len(r.json()["error"]) > 15


def test_size_and_cache_headers():
    r = web.post("/api/look", content=b"x" * 400_001, headers={"content-type": "application/json"})
    assert r.status_code == 413
    assert web.get("/api/sample").headers["cache-control"] == "private, no-store"


def test_the_note_without_a_model_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    got = web.post("/api/note", json={"changes": [STOP]}).json()
    assert got["written_by"] == "rules" and "No language model" in got["why_rules"]
    assert f"Stopped this quarter: {STOP['item']}." in got["lines"] and STOP["item"] in got["explanation"]


def test_a_dead_gateway_gives_the_plain_note(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    got = web.post("/api/note", json={}).json()
    assert got["written_by"] == "rules" and "did not answer" in got["why_rules"]


@pytest.mark.parametrize(("text", "why"), [
    ("{stop} is stopped. This frees the C++ senior.", ""),
    ("The C++ senior is busy.", "did not say"),
    ("{stop} is stopped and saves $999k.", "not in the facts: 999"),
    ("{stop} is stopped, which frees twelve days.", "number as a word"),
    ("{stop} is stopped, so the etch model will ship.", "made a promise"),
    ("", "empty"), ("{stop} " + "word " * 100, "too long")])
def test_the_model_text_is_checked(text, why):
    seen = look([STOP]).json()
    got = note.write(seen, chat=lambda *_: text.format(stop=STOP["item"]))
    assert (got["written_by"] == "model") == (why == "") and why in got["why_rules"]
    if why:
        assert got["explanation"] == note.explanation(seen)


def test_the_request_to_the_gateway_has_the_usual_form(monkeypatch):
    sent = {}

    def post(url, **kw):
        sent.update(url=url, **kw)
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]}, request=httpx.Request("POST", url))

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gate/v1/")
    monkeypatch.setattr(httpx, "post", post)
    assert note.gateway("s", "p") == "ok"
    assert sent["url"] == "http://gate/v1/chat/completions" and json.dumps(sent["json"])
