"""The sample pilot end to end, and what happens to a reader's own input."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from golive.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.fixture
def w():
    return client.get("/api/sample").json()


def post(path, w, status=200, **more):
    r = client.post(f"/api/{path}", json={"workspace": w, **more})
    assert r.status_code == status, r.text
    return r.json()


def by_id(run):
    return {q["id"]: q for q in run["questions"]}


def test_first_screen_says_nobody_can_open_and_where_each_answer_is_lost(w):
    run = post("run", w, trial=w["pilot"])
    q = by_id(run)
    assert run["people_open"] == 0 and run["failed"] == 13 and run["leaks"] == 8
    assert q["q1"]["lost_at"] == "current" and q["q2"]["lost_at"] == "whole" and q["q5"]["lost_at"] == "permitted"
    assert q["q13"]["ok"] and not any(t["open"] for t in run["teams"])
    pricing = next(t for t in run["teams"] if t["name"] == "Pricing")
    assert "filter" in pricing["why"]


def test_plan_for_three_days_opens_three_teams_and_one_more_day_opens_all(w):
    a = post("plan", w)
    now, everything = a["by_date"], a["full"]
    assert (now["people"], now["days"]) == (190, 2.5) and "Branch counter" not in now["teams"]
    assert (everything["people"], everything["days"]) == (500, 4.0)
    assert everything["held_back"] == {"asked": 5, "failed": []}
    assert next(c for c in everything["changes"] if c["knob"] == "glossary")["without"] == ["q4"]
    w["days_left"] = 4
    assert post("plan", w)["by_date"]["people"] == 500


def test_stricter_filter_rule_changes_the_plan(w):
    w["filter_rule"] = "search"
    a = post("plan", w)
    assert a["full"]["config"]["permission"] == "before" and a["full"]["days"] == 6.5
    assert a["full"]["config"]["passages"] == 3


def test_filter_after_search_starves_a_question_that_the_filter_before_search_answers(w):
    full = post("plan", w)["full"]["config"]
    starved = by_id(post("run", w, trial={**full, "passages": 3}))["q3"]
    assert starved["lost_at"] == "prompt" and starved["removed"] == ["Collecting overdue accounts"] * 3
    assert by_id(post("run", w, trial={**full, "passages": 3, "permission": "before"}))["q3"]["ok"]


def test_held_back_questions_never_steer_the_plan(w):
    before = post("plan", w)
    for q in w["questions"]:
        if q.get("held_back"):
            q.update(expect="answer", document="yard-safety", facts=["never written anywhere"])
    after = post("plan", w)
    assert after["full"]["config"] == before["full"]["config"]
    assert len(after["full"]["held_back"]["failed"]) == 5 and after["full"]["people"] == 0


def test_plan_agrees_with_a_run_of_the_same_settings(w):
    for plan in (post("plan", w)["by_date"], post("plan", w)["full"]):
        run = post("run", w, trial=plan["config"])
        assert run["people_open"] == plan["people"] and run["days"] == plan["days"] and run["cost"] == plan["cost"]


def test_document_that_is_wrong_is_named_as_beyond_any_setting(w):
    doc = next(d for d in w["documents"] if d["id"] == "scanner-errors")
    doc["text"] = doc["text"].replace("Take off the last pallet", "Call the shift lead")
    a = post("plan", w)
    assert a["full"] is None and [s["id"] for s in a["stuck"]] == ["q8"] and "does not say" in a["stuck"][0]["reason"]


def test_own_small_pilot(w):
    w.update(teams=[{"name": "Nurses", "people": 12}], glossary=[],
             documents=[{"id": "leave", "title": "Leave", "readers": ["everyone"], "text": "Nurses get 28 days of leave."}],
             questions=[{"id": "a", "text": "How many days of leave?", "team": "Nurses", "document": "leave",
                         "facts": ["28 days"]}])
    a = post("plan", w)
    assert a["by_date"]["people"] == 12 and a["by_date"]["days"] == 0 and a["by_date"]["changes"] == []


@pytest.mark.parametrize("break_it,says", [
    (lambda w: w["questions"][0].update(document="nope"), "q1"),
    (lambda w: w["questions"][0].update(team="Nobody"), "Nobody"),
    (lambda w: w["documents"][0].update(readers=["Ghosts"]), "Ghosts"),
    (lambda w: w["documents"].append(dict(w["documents"][0])), "share"),
    (lambda w: w["documents"][0].update(text="x" * 9000), "8000"),
    (lambda w: w["effort"].pop("search"), "search"),
    (lambda w: w.update(days_left=-1), "Working days left"),
    (lambda w: w.update(questions=[]), "Questions"),
])
def test_bad_input_is_refused_with_a_sentence(w, break_it, says):
    break_it(w)
    assert says in post("run", w, 422, trial=w["pilot"])["detail"]


def test_not_json_and_too_large():
    assert client.post("/api/run", content="{", headers={"content-type": "application/json"}).status_code == 422
    assert client.post("/api/run", content="x" * 700_000).status_code == 413


def test_text_without_any_searchable_word(w):
    w.update(documents=[{"id": "d", "title": "D", "readers": ["everyone"], "text": "…"}], glossary=[],
             questions=[{"id": "a", "text": "???", "team": "Pricing", "document": "d", "facts": ["…"]}])
    assert post("run", w, trial=w["pilot"])["questions"][0]["id"] == "a"
    assert post("plan", w)["tried"] > 0


def test_answer_is_held_when_the_prompt_holds_restricted_text(w):
    r = post("answer", w, 409, trial=w["pilot"], question="q5")
    assert "Margin floors" in r["detail"]
    assert post("answer", w, 404, trial=w["pilot"], question="zz")["detail"]


def test_answer_without_a_model_quotes_and_with_a_failing_one_too(w, monkeypatch):
    full = post("plan", w)["full"]["config"]
    r = post("answer", w, trial=full, question="q1")
    assert r["source"] == "rules" and r["facts"] == [{"fact": "45 days", "said": True}]
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert post("answer", w, trial=full, question="q1")["source"] == "rules"
    assert post("answer", w, trial=full, question="q11")["source"] == "declined"


def test_answer_from_a_real_http_model(w, monkeypatch):
    seen = {}

    class Model(BaseHTTPRequestHandler):
        def do_POST(self):
            seen["path"] = self.path
            seen["body"] = json.loads(self.rfile.read(int(self.headers["content-length"])))
            reply = {"choices": [{"message": {"content": '{"answer": "Within 45 days.", "passages": [1]}'}}]}
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(reply).encode())

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}")
    r = post("answer", w, trial=post("plan", w)["full"]["config"], question="q1")
    server.shutdown()
    assert r["source"] == "model" and r["text"] == "Within 45 days." and seen["path"] == "/v1/chat/completions"
    assert "45 days" in seen["body"]["messages"][1]["content"]


def test_note_names_teams_work_and_what_is_still_wrong(w):
    text = post("note", w, trial=post("plan", w)["by_date"]["config"])["text"]
    for part in ("190 of 500", "2.5 days", "Branch counter: wait", "When does an RMA run out?", "Pricing: open"):
        assert part in text


def test_note_never_reads_as_if_passing_questions_leak(w):
    assert "No prompt holds text the asker may not read." in post("note", w, trial=post("plan", w)["full"]["config"])["text"]
    assert "In 8 questions the prompt holds text the asker may not read." in post("note", w, trial=w["pilot"])["text"]


def test_health_and_page():
    assert client.get("/health").json() == {"status": "ok"}
    assert "<title>" in client.get("/").text


def test_held_back_question_catches_a_plan_that_fits_the_working_questions_too_closely(w):
    """Once parental leave is documented, no working question needs the refusal rule, but q17 still does."""
    w["documents"].append({"id": "leave", "title": "Holiday rules", "readers": ["everyone"],
                           "text": "## Parental leave\nDrivers and all other staff get 12 weeks of parental leave."})
    next(q for q in w["questions"] if q["id"] == "q11").update(expect="answer", document="leave", facts=["12 weeks"])
    full = post("plan", w)["full"]
    assert full["config"]["refuse"] == "off" and full["held_back"]["failed"] == ["q17"]
    assert "Branch counter" not in full["teams"]
