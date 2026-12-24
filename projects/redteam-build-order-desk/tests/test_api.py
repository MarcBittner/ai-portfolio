import copy

import pytest
from fastapi.testclient import TestClient

from buildorder import note
from buildorder.main import app

web = TestClient(app)


@pytest.fixture
def sample():
    return web.get("/api/sample").json()


def ask(plan, order=None):
    r = web.post("/api/plan", json={"plan": plan, "order": order})
    assert r.status_code == 200, r.text
    return r.json()


def test_sample_story(sample):
    asked, best = ask(sample["plan"], sample["order"]), ask(sample["plan"])
    assert asked["kept"] < best["kept"] < len(best["reports"])
    assert best["order"][0] == "grader"
    assert "agent" in [h["id"] for h in best["hold"]]


def test_worse_grader_evidence_changes_the_advice(sample):
    plan = copy.deepcopy(sample["plan"])
    next(b for b in plan["builds"] if b["id"] == "grader")["evidence"]["missed"] = 6
    best = ask(plan)
    assert "grader" not in best["order"]
    assert "never" in next(h for h in best["hold"] if h["id"] == "grader")["reason"]


def test_accepting_the_way_out_keeps_the_report(sample):
    plan = sample["plan"]
    late = next(r for r in ask(plan)["reports"] if not r["on_time"])
    for field in ("scope", "due"):
        if late["ways_out"][field] is None:
            continue
        changed = copy.deepcopy(plan)
        next(e for e in changed["engagements"] if e["id"] == late["id"])[field] = late["ways_out"][field]
        assert next(r for r in ask(changed)["reports"] if r["id"] == late["id"])["on_time"]


@pytest.mark.parametrize("change,words", [
    (lambda p: p["engagements"][0].update(due=99), "Corvane pre-release safeguard test, due week: must be"),
    (lambda p: p["engagements"][0].update(due=16), "Corvane pre-release safeguard test"),
    (lambda p: p["engagements"][0].update(scope=-1), "Corvane pre-release safeguard test, scenarios: must be"),
    (lambda p: p["engagements"][0].update(scope=1.5), "whole number"),
    (lambda p: p["builds"][5]["evidence"].update(missed=99), "Automatic severity grader"),
    (lambda p: p["engagements"][0].update(requires=["nope"]), "nope"),
    (lambda p: p["builds"][0].update(needs=[p["builds"][0]["id"]]), "circle"),
    (lambda p: p["builds"][1].update(id=p["builds"][0]["id"]), "twice"),
    (lambda p: p["pools"].pop("grade"), "grade")])
def test_wrong_input_is_refused_in_plain_words(sample, change, words):
    change(sample["plan"])
    r = web.post("/api/plan", json={"plan": sample["plan"]})
    assert r.status_code == 422
    assert words in r.json()["error"]


def test_unknown_or_repeated_build_in_the_order_is_refused(sample):
    for order in (["nope"], ["grader", "grader"]):
        assert web.post("/api/plan", json={"plan": sample["plan"], "order": order}).status_code == 422


def test_plan_file_round_trip_and_bad_files(sample):
    text = web.post("/api/yaml", json={"plan": sample["plan"]}).json()["text"]
    assert web.post("/api/parse", json={"text": text}).json()["plan"] == sample["plan"]
    for bad in ("a: [", "just words", "", "a: &x [1]\nb: *x", "weeks: 2026-01-01"):
        r = web.post("/api/parse", json={"text": bad})
        assert r.status_code == 422, bad
        assert r.json()["error"]


CSV = "transcript,expert,grader\nt1,4,4\nt2,3,1\nt3,0,3\nt4,1,0\nt5,3,3\n"


def test_double_read_file_is_counted():
    r = web.post("/api/grader", json={"text": CSV, "severe_from": 3}).json()
    assert (r["read"], r["severe_checked"], r["missed"], r["false_alarms"]) == (5, 3, 1, 1)
    assert r["missed_ids"] == ["t2"]


@pytest.mark.parametrize("text,words", [
    ("a,b\n1,2", "columns"), ("transcript,expert,grader\nt1,9,1", "line 2"), ("transcript,expert,grader\nt1,,1", "line 2"),
    (CSV + "t1,4,4\n", "twice"), ("transcript,expert,grader\nt1,0,0", "no severe")])
def test_a_bad_double_read_file_is_refused(text, words):
    r = web.post("/api/grader", json={"text": text})
    assert r.status_code == 422
    assert words in r.json()["error"]


def facts(sample):
    return note.facts(ask(sample["plan"]))


def good_answer(f):
    return {"opening": f"Build {f['first_build']} first.",
            "reports": [{"id": r["id"], "status": r["status"], "line": f"{r['name']} has {r['delivered']} of {r['scope']}."}
                        for r in f["reports"]], "ask": "Please agree the open point."}


def test_note_accepts_a_model_answer_that_matches_the_plan(sample):
    f = facts(sample)
    assert note.problem(good_answer(f), f) == ""


def test_note_refuses_a_wrong_status_number_or_missing_report(sample):
    f = facts(sample)
    a = good_answer(f)
    a["reports"][0]["status"] = "late" if f["reports"][0]["status"] == "on time" else "on time"
    assert "status" in note.problem(a, f)
    b = good_answer(f)
    b["reports"][1]["line"] += " We expect 777."
    assert "777" in note.problem(b, f)
    c = good_answer(f)
    c["reports"].pop()
    assert "left out" in note.problem(c, f)
    d = good_answer(f)
    d["opening"] = "All is well."
    assert "first build" in note.problem(d, f)
    assert note.problem(["x"], f)


def test_note_falls_back_when_the_model_is_gone(sample, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = web.post("/api/note", json={"plan": sample["plan"]}).json()
    assert r["by_model"] is False
    assert "no answer" in r["checked"]
    assert all(x["name"] in r["text"] for x in ask(sample["plan"])["reports"])


def test_note_uses_a_checked_model_answer_and_drops_a_wrong_one(sample, monkeypatch):
    f = facts(sample)
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway")
    monkeypatch.setattr(note, "call_model", lambda *_: (good_answer(f), "test-model"))
    assert web.post("/api/note", json={"plan": sample["plan"]}).json()["by_model"] is True
    monkeypatch.setattr(note, "call_model", lambda *_: ({**good_answer(f), "ask": "Pay 5000."}, "test-model"))
    r = web.post("/api/note", json={"plan": sample["plan"]}).json()
    assert r["by_model"] is False
    assert "5000" in r["checked"]


def test_levers_are_real_replans(sample):
    rows = web.post("/api/levers", json={"plan": sample["plan"]}).json()["levers"]
    assert {r["id"] for r in rows} == {"engineer", "attack", "run", "grade", "write"}


def test_large_body_is_refused():
    assert web.post("/api/parse", content=b"x" * 300_000).status_code == 413


def test_putting_a_held_build_first_brings_what_it_needs(sample):
    held = next(h for h in ask(sample["plan"])["hold"] if h["id"] == "intake")
    assert held["put_first"][:2] == ["findings", "intake"]
    assert next(b for b in ask(sample["plan"], held["put_first"])["builds"] if b["id"] == "intake")["built"]


def test_a_plan_file_error_names_the_report(sample):
    text = web.post("/api/yaml", json={"plan": sample["plan"]}).json()["text"].replace("scope: 150", "scope: 0")
    assert "Corvane pre-release safeguard test, scenarios" in web.post("/api/parse", json={"text": text}).json()["error"]


def test_the_page_shows_what_each_build_saves_and_what_its_prototype_costs(sample):
    d = ask(sample["plan"])
    effect = {b["id"]: b["effect"] for b in [*d["builds"], *d["hold"]]}
    assert effect["grader"] == "Cuts hours per scenario by 60% for expert reviewers, once the check below trusts it."
    assert effect["sandbox"] == "Runs cannot start without it for Veldane cyber capability evaluation, Ostrel loss-of-control test."
    assert effect["findings"] == ("Cuts hours per scenario by 40% for researchers. "
                                  "Until it is built, its prototype costs each week: 14 h of researchers, 4 h of expert reviewers.")
    assert effect["intake"].startswith("Cuts hours per scenario by 30% for red-teamers, in misuse and biology tests only. ")
    assert "Needs Findings database and report builder first." in effect["intake"]


def test_a_held_build_does_not_claim_an_empty_queue(sample):
    # After the bad grader evidence, attack writing has a queue, yet starting the intake agent first saves nothing.
    plan = copy.deepcopy(sample["plan"])
    plan["engagements"][0]["scope"] = 135
    next(b for b in plan["builds"] if b["id"] == "grader")["evidence"].update(severe_checked=60, missed=4)
    d = ask(plan)
    assert max(d["steps"][0]["waiting"]) > 100
    assert "waiting" not in next(h for h in d["hold"] if h["id"] == "intake")["reason"]


def test_one_visitors_search_does_not_hold_up_another_ones_plan(sample, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    from buildorder import engine
    started, go, real = Event(), Event(), engine.search

    def slow(plan):
        started.set()
        go.wait(10)
        return real(plan)
    monkeypatch.setattr(engine, "search", slow)
    plan = copy.deepcopy(sample["plan"])
    plan["pools"]["attack"]["hours"] = 123
    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(web.post, "/api/plan", json={"plan": plan})
        try:
            assert started.wait(5)
            other = pool.submit(web.post, "/api/plan", json={"plan": sample["plan"], "order": sample["order"]})
            assert other.result(timeout=5).status_code == 200
        finally:
            go.set()
        assert first.result(timeout=20).status_code == 200


@pytest.mark.parametrize("line,words", [
    ("Five of five reports hold.", "5 of 5"), ("One of five reports holds.", "1 of 5"), ("Twenty reports are waiting.", "20"), ("5 of 4 reports hold.", "5 of 4")])
def test_note_refuses_wrong_counts_written_as_words_or_swapped(sample, line, words):
    f = facts(sample)
    a = good_answer(f)
    a["opening"] += " " + line
    assert words in note.problem(a, f)


def test_the_note_names_each_build_of_this_week(sample):
    plan = copy.deepcopy(sample["plan"])
    next(b for b in plan["builds"] if b["id"] == "grader")["evidence"].update(severe_checked=60, missed=4)
    text = web.post("/api/note", json={"plan": plan}).json()["text"]
    assert len(ask(plan)["this_week"]) > 1
    assert all(b["name"] in text.split("\n")[0] for b in ask(plan)["this_week"])


def test_the_figures_the_readme_promises(sample):
    plan = copy.deepcopy(sample["plan"])
    assert ask(plan, sample["order"])["kept"] == 1
    best = ask(plan)
    corvane = best["reports"][0]
    # 46 reviewer hours less 4 for a prototype: 42 + 42, then 21 and 30 while the grader is proven.
    assert (best["kept"], corvane["delivered"], corvane["ways_out"]) == (4, 135, {"scope": 135, "due": 5})
    assert (best["outcomes"], best["complete"]) == (3972, True)
    plan["engagements"][0]["scope"] = 135
    assert ask(plan)["kept"] == 5
    count = web.post("/api/grader", json={"text": sample["csv"]}).json()
    assert (count["severe_checked"], count["missed"]) == (60, 4)
    next(b for b in plan["builds"] if b["id"] == "grader")["evidence"].update(severe_checked=60, missed=4)
    after = ask(plan)
    assert after["kept"] == 3
    assert "grader" not in after["order"]
