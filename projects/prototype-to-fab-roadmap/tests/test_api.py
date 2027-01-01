import asyncio
import json
import threading

import httpx
import pytest
from fastapi.testclient import TestClient

from fabroadmap import main, note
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


def test_the_guided_path_shows_the_numbers_in_the_readme():
    def at(changes):
        seen, told = look(changes).json(), web.post("/api/advice", json={"changes": changes}).json()
        gain = next(r["gain"] for r in told["ai"]["rows"] if r["item"] == "Etch endpoint model")
        return sum(i["status"] == "on track" for i in seen["items"]), note.money(seen["loss"]), round(gain), told

    *start, told = at([])
    assert start == [4, "$441k", -55]
    changes = [s["change"] for s in told["advice"]["steps"]]
    assert [c["type"] for c in changes] == ["support", "pause", "top"]
    assert at(changes)[:2] == (6, "$146k")
    *end, told = at([*changes, {"type": "fail", "item": "Etch endpoint model", "days": 8}])
    assert end[1:] == ["$315k", 62]
    assert told["advice"]["steps"][0]["text"] == "Write Etch endpoint model with AI"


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


def test_a_crowd_waiting_for_advice_does_not_hold_up_the_rest(monkeypatch):
    known = {"changes": [{"type": "cost", "item": STOP["item"], "cost": 7}]}
    assert web.post("/api/advice", json=known).status_code == 200
    gate = threading.Event()

    def slow(*_):
        gate.wait(20)
        return {}

    monkeypatch.setattr(main, "advice_view", slow)

    async def crowd():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            asks = [asyncio.create_task(c.post("/api/advice", json={"changes": [STOP | {"n": n}]})) for n in range(60)]
            try:
                await asyncio.sleep(0.5)
                for other in (c.get("/health"), c.post("/api/look", json={}), c.post("/api/advice", json=known)):
                    assert (await asyncio.wait_for(other, 5)).status_code == 200
            finally:
                gate.set()
                await asyncio.gather(*asks)

    asyncio.run(crowd())


@pytest.mark.parametrize(("field", "value", "words"), [
    ("freezes", [6.5, 12], "whole weeks from 1 to 26"), ("freezes", [0, 12], "whole weeks from 1 to 26"),
    ("freezes", [6, 99], "whole weeks from 1 to 26"), ("late_share", 4, "from 0 to 100 %"),
    ("late_share", None, "from 0 to 100 %"), ("roadmap", "x" * 150_001, "roadmap table is too long")])
def test_a_wrong_field_is_named_as_on_the_page(field, value, words):
    body = web.post("/api/export", json={}).json() | {"freezes": [6, 12], "late_share": 0.5, field: value}
    r = web.post("/api/import", json=body)
    assert r.status_code == 422 and words in r.json()["error"]


@pytest.mark.parametrize("body", [b"", b"{", b"[]", b"[" * 50_000, b"\xff\xfe"])
def test_a_broken_body_is_answered_in_words(body):
    r = web.post("/api/look", content=body, headers={"content-type": "application/json"})
    assert r.status_code in (400, 422) and r.json() == {"error": "This request cannot be read."}


def test_an_unknown_address_leads_back_to_the_roadmap():
    page = web.get("/nope")
    assert page.status_code == 404 and '<a href="/">' in page.text
    assert web.get("/api/nope").json() == {"error": "There is nothing at this address."}


def test_support_is_shown_for_everyone_who_gives_it():
    people = {p["name"]: p for p in look().json()["people"]}
    assert people["Database engineer"]["support"] == 1 and people["Database engineer"]["has"] == 48
    assert all("helps" not in p for p in people.values())


def test_the_note_without_a_model_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    got = web.post("/api/note", json={"changes": [STOP]}).json()
    assert got["written_by"] == "rules" and "No language model" in got["why_rules"]
    assert f"Stopped this quarter: {STOP['item']}." in got["lines"] and STOP["item"] in got["explanation"]


def test_a_dead_gateway_gives_the_plain_note(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    got = web.post("/api/note", json={}).json()
    assert got["written_by"] == "rules" and "did not answer" in got["why_rules"]


def test_the_note_counts_one_as_one():
    view = look().json() | {"busiest": {"name": "QA", "waiting": 1, "items": ["X"]}}
    assert "Longest queue: QA. 1 item waits 1 day in total." in note.explanation(view)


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
