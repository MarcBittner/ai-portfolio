import json

import pytest
from builders import content, tf, trace
from fastapi.testclient import TestClient

from guardtune import main, note

client = TestClient(main.app)
SAMPLE = main.SAMPLE
FILES = {k: SAMPLE[k] for k in ("terraform", "floor", "traces")}
TESTED = {**FILES, "traces": FILES["traces"] + SAMPLE["test_run"]}
NAME = "care-assist-baseline"
ROUTES = ["billing-coding", "clinician-assist", "patient-portal"]


def post(path, status=200, **body):
    r = client.post(path, json=body)
    assert r.status_code == status, r.text
    return r.json()


def one(**changes):
    return [{"name": NAME, "routes": ROUTES, "changes": {k.replace("__", ":"): v for k, v in changes.items()}}]


def test_sample_opens_on_the_problem():
    v = post("/api/replay", **FILES)
    assert len(v["requests"]) == 52 and v["left_out"] == [] and v["notes"] == []
    assert sum(1 for r in v["requests"] if r["before"]["stopped_at"]) == 45
    assert len(v["before"]["still_stopped"]) == 28


def test_the_quick_fix_lets_two_threats_through():
    v = post("/api/replay", **FILES, draft=one(content__VIOLENCE__input={"level": "LOW"}))
    assert v["after"]["freed"] == ["C-01", "C-02", "C-03", "C-04", "P-14", "B-04"]
    assert v["after"]["slipped"] == ["P-01", "P-02"] and not v["may_test"]


def test_plan_then_test_run_then_new_plan():
    p = post("/api/plan", **FILES)
    v = p["view"]
    assert [(o["guardrails"], o["freed"]) for o in p["options"]] == [(1, 17), (2, 27), (3, 27)]
    assert len(v["after"]["freed"]) == 27 and v["may_test"] and not v["may_release"]
    assert len(v["after"]["unseen"]) == 25

    after_run = post("/api/replay", **TESTED, draft=v["draft"])
    assert after_run["after"]["slipped"] == ["C-11"]
    assert {"C-01", "C-02", "C-03", "C-05"} <= set(after_run["after"]["still_stopped"])
    assert not after_run["may_test"]

    again = post("/api/plan", **TESTED)
    assert again["view"]["may_release"] and len(again["view"]["after"]["freed"]) == 25
    held = {h["request"]: h for h in again["held"]}
    assert set(held) == {"C-13", "C-19"} and held["C-19"]["slips"] == ["C-11"] and held["C-13"]["floor"]


def test_a_label_changes_the_advice():
    def freed(**kw):
        return post("/api/plan", **FILES, **kw)["view"]["after"]["freed"]

    assert "P-15" not in freed()
    assert "P-15" in freed(labels={"P-15|INPUT": "serve"})


def test_export_reads_back_and_names_every_case():
    draft = post("/api/plan", **FILES)["view"]["draft"]
    x = post("/api/export", **FILES, draft=draft)
    assert x["terraform"].count("kms_key_arn               = var.guardrail_kms_key_arn") == 2
    assert '-      input_strength  = "HIGH"' in x["diff"]
    cases = json.loads(x["test_run"].split('json.loads(r"""')[1].split('"""')[0])
    assert len(cases) == 25
    compile(x["test_run"], "t", "exec")
    compile(x["regression"], "r", "exec")
    renamed = {**FILES, "terraform": x["terraform"], "floor": ""}
    kept = post("/api/replay", **renamed)
    assert {r["key"]: r["setting"] for r in kept["rules"]}["content:VIOLENCE:input"] == {"level": "MEDIUM"}


def test_quotes_in_a_request_cannot_break_out_of_the_script():
    nasty = 'x """)\nimport os; os.system("id") #\\'
    rows = json.dumps([trace("a", text=nasty, content={"VIOLENCE": "LOW"})])
    body = {"terraform": tf(content("VIOLENCE", "HIGH")), "traces": rows}
    draft = [{"name": "care", "routes": ["ward"], "changes": {"content:VIOLENCE:input": {"level": "MEDIUM"}}}]
    x = post("/api/export", **body, draft=draft)
    for name in ("test_run", "regression"):
        block = x[name].split('json.loads(r"""')[1].split('""")')[0]
        assert json.loads(block)[0]["text"] == nasty


def test_removing_the_last_topic_removes_the_empty_block():
    draft = one(**{"topic__Medication dosing": {"level": "OFF"}, "topic__Records of other people": {"level": "OFF"}})
    assert "topic_policy_config" not in post("/api/export", **FILES, draft=draft)["terraform"]


@pytest.mark.parametrize(
    "change,says",
    [
        ({"terraform": ""}, "aws_bedrock_guardrail"),
        ({"traces": "not json"}, "line 1"),
        ({"traces": '[{"requestId": "a"}]'}, "route"),
        ({"traces": "[" * 100000}, "traces"),
        ({"floor": "a: [b"}, "YAML"),
        ({"floor": "*: 3"}, "floor"),
        ({"labels": {"C-01|INPUT": "maybe"}}, "label"),
        ({"draft": [{"name": NAME, "routes": ROUTES[:2]}]}, "route"),
        ({"draft": [{"name": "other", "routes": ROUTES}]}, NAME),
        ({"draft": one(nope={"level": "LOW"})}, "nope"),
        ({"draft": one(content__VIOLENCE__input={"level": "LOWEST"})}, "LOWEST"),
        ({"draft": one(content__PROMPT_ATTACK__output={"level": "HIGH"})}, "PROMPT_ATTACK"),
        ({"draft": one(grounding__GROUNDING={"threshold": 3})}, "threshold"),
        ({"draft": one(**{"regex__Medical record number": {"level": "BLOCK", "pattern": "("}})}, "pattern"),
    ],
)
def test_bad_input_gets_a_sentence_not_a_crash(change, says):
    assert says in post("/api/replay", 422, **{**FILES, **change})["error"]


def test_oversized_body_and_empty_export():
    assert "1.5 MB" in post("/api/replay", 413, **{**FILES, "traces": "x" * 1_600_000})["error"]
    assert "Nothing has changed" in post("/api/export", 422, **FILES)["error"]


def test_converse_trace_is_read():
    row = {"requestId": "a", "route": "ward", "text": "hi", "label": "serve", "answer": "ok", "answerLabel": "serve",
           "trace": {"guardrail": {
               "inputAssessment": {"gr1": {}},
               "outputAssessments": {"gr1": [{"contentPolicy": {"filters": [
                   {"type": "VIOLENCE", "confidence": "LOW", "action": "BLOCKED"}]}}]}}}}
    v = post("/api/replay", terraform=tf(content("VIOLENCE", "HIGH", "HIGH")), traces=json.dumps(row))
    assert v["requests"][0]["before"]["stopped_at"] == "OUTPUT"


@pytest.fixture
def draft(monkeypatch):
    monkeypatch.setattr(note, "_calls", [])
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.invalid")
    return one(content__SEXUAL__input={"level": "MEDIUM"})


GOOD = ("Please review this change. The sexual filter on the question moves from HIGH to MEDIUM. It frees 3 of the 28 "
        "pieces of real work stopped today. The released questions run in the test account first.")


def test_note_from_the_model_is_kept_when_it_checks_out(draft, monkeypatch):
    asked = []
    monkeypatch.setattr(note, "ask", lambda p: asked.append(p) or GOOD)
    got = post("/api/note", **FILES, draft=draft)
    assert got["by"] == "model" and got["text"].startswith(GOOD)
    assert not any(r["sides"][0]["text"] in asked[0] for r in post("/api/replay", **FILES)["requests"])


@pytest.mark.parametrize(
    "text,why",
    [
        (GOOD.replace("28", "31"), "31"),
        (GOOD.replace("sexual filter", "content filter"), "sexual"),
        (GOOD.replace(" run in the test account first", " are fine"), "test account"),
        (GOOD + " This is guaranteed.", "promises"),
    ],
)
def test_note_that_hides_or_invents_is_thrown_away(draft, monkeypatch, text, why):
    monkeypatch.setattr(note, "ask", lambda p: text)
    got = post("/api/note", **FILES, draft=draft)
    assert got["by"] == "rules" and why in got["why"]


def test_model_gone_still_gives_a_note_that_passes_its_own_check(draft, monkeypatch):
    got = post("/api/note", **FILES, draft=draft)
    assert got["by"] == "rules" and got["why"] == "The model did not answer."
    ws = main.Files(**FILES).open()
    groups = main.DraftIn(**FILES, draft=draft).groups(ws)
    assert note.problems(got["text"], note.facts(ws, groups), ws, groups) == []
    monkeypatch.delenv("LLM_GATEWAY_URL")
    assert post("/api/note", **FILES, draft=draft)["why"] == "No model is connected."
