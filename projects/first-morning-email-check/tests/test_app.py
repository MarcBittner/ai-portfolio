import json

import pytest
from fastapi.testclient import TestClient
from test_check import RIGHT

from firstmail import check, sample_files, stages
from firstmail.main import SAMPLE_DAY, app

web = TestClient(app)


def post(path="check", **more):
    body = {"files": sample_files(), "today": "2027-03-09", "answers": {}} | more
    return web.post(f"/api/{path}", json=body)


def test_health_and_sample():
    assert web.get("/health").json() == {"ok": True}
    assert web.get("/api/sample").json()["today"] == "2027-03-09"


def test_the_next_export_keeps_the_answers_and_asks_only_what_is_new():
    r = post(files=sample_files(later=True), today="2027-03-10", answers=RIGHT).json()
    assert r["dropped"] == ["missing:accounts"]
    assert [p["id"] for p in r["points"] if p["answer"] is None] == ["stage:On hold"]
    waiting = [s["name"] for s in r["sellers"] if not s["ready"]]
    assert waiting == ["Dana Whitlock"]
    nina = next(s for s in r["sellers"] if s["name"] == "Nina Costa")
    assert "Garage reopening, Oak Street Garage, $7,700: closes in 7 days and has no next step." in [x["text"] for x in nina["lines"]]
    done = post(files=sample_files(later=True), today="2027-03-10", answers=RIGHT | {"stage:On hold": "lost"}).json()
    assert all(s["ready"] for s in done["sellers"])


def test_bad_input_gets_a_sentence():
    assert "missing: deals" in post(files={k: v for k, v in sample_files().items() if k != "deals"}).json()["error"]
    assert post(files=sample_files() | {"deals": "a,b\n1,2"}).status_code == 422
    assert post(today="soon").status_code == 422
    assert post(files=sample_files() | {"deals": "x" * 2_100_000}).status_code == 413
    assert web.get("/api/none").status_code == 404


@pytest.mark.parametrize("change", [
    {"today": "0001-01-01"}, {"today": "9999-12-31"},
    {"files": sample_files() | {"report": "owner_id,open_deals,open_amount\nU1,\u00b2,5"}},
    {"files": sample_files() | {"report": "owner_id,open_deals,open_amount\nU1," + "9" * 30 + ",5"}}])
def test_odd_dates_and_numbers_get_a_sentence(change):
    r = post(**change)
    assert r.status_code == 422 and r.json()["error"].endswith(".")


def test_a_fault_nobody_thought_of_gets_a_sentence_too(monkeypatch):
    def broken(*_, **__):
        raise RuntimeError("inside")
    monkeypatch.setattr(check, "run", broken)
    r = TestClient(app, raise_server_exceptions=False).post(
        "/api/check", json={"files": sample_files(), "today": "2027-03-09", "answers": {}})
    assert r.status_code == 500 and "inside" not in r.text and "could not be checked" in r.json()["error"]


def say(value, why="Traffic follows the order."):
    return lambda system, prompt: json.dumps({"meaning": value, "why": why})


@pytest.fixture(scope="module")
def result():
    return check.run(check.load(sample_files()), {}, SAMPLE_DAY[False])


def test_model_answer_is_used_only_if_the_report_still_adds_up(result):
    ok = stages.ask(result, "Pending traffic", [], say("won"))
    assert (ok["value"], ok["source"]) == ("won", "model")
    no = stages.ask(result, "Pending traffic", [], say("open"))
    assert (no["value"], no["source"]) == ("won", "rule") and "Still open" in no["note"]


@pytest.mark.parametrize("text", ["", "won", "{}", '{"meaning": "maybe", "why": "x"}', '{"meaning": ["won"], "why": 1}', None, "{]}"])
def test_unusable_model_answers_fall_back(result, text):
    assert stages.ask(result, "Pending traffic", [], lambda *_: text)["source"] == "rule"


def test_dead_gateway_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = post("stage", stage="Pending traffic")
    assert r.status_code == 422  # answers do not belong in this request
    r = web.post("/api/stage", json={"files": sample_files(), "today": "2027-03-09", "stage": "Pending traffic"}).json()
    assert r["source"] == "rule" and r["value"] == "won" and "no usable answer" in r["note"]


def test_only_stage_names_reach_the_model(result):
    seen = []
    stages.ask(result, "Pending traffic", ["Pending traffic", "Proposal"], lambda s, p: seen.append(p) or "")
    assert json.loads(seen[0]) == {"all_stages": ["Pending traffic", "Proposal"], "explain": "Pending traffic"}
