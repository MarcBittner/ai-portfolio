"""Cases where the desk once said something that was not so."""

import json

import pytest
from builders import content, pii, regex, tf, trace
from fastapi.testclient import TestClient

from guardtune import main, note

client = TestClient(main.app)
FILES = {k: main.SAMPLE[k] for k in ("terraform", "floor", "traces")}
ROUTES = ["billing-coding", "clinician-assist", "patient-portal"]


def post(path, status=200, **body):
    r = client.post(path, json=body)
    assert r.status_code == status, r.text
    return r.json()


def one(**changes):
    return [{"name": "care-assist-baseline", "routes": ROUTES,
             "changes": {k.replace("__", ":"): v for k, v in changes.items()}}]


def test_a_changed_label_does_not_rename_the_terraform_resource():
    x = post("/api/export", **FILES, labels={"P-15|INPUT": "serve"},
             draft=one(content__VIOLENCE__input={"level": "MEDIUM"}))
    assert 'resource "aws_bedrock_guardrail" "care_assist"' in x["terraform"]


def test_stopping_work_that_passes_today_is_not_ready_for_production():
    v = post("/api/replay", **FILES, draft=one(pii__PHONE={"level": "BLOCK"}))
    assert v["after"]["newly_stopped"] == ["C-26"]
    assert v["may_test"] and not v["may_release"]
    assert [g["requests"] for g in v["gate"] if not g["ok"]] == [["C-26"]]


def test_the_note_shows_a_narrowed_pattern():
    draft = post("/api/plan", **FILES)["view"]["draft"]
    text = post("/api/note", **FILES, draft=draft)["text"]
    assert r"medical record number from BLOCK \b\d{7,10}\b to ANONYMIZE \b\d{7}\b" in text


def test_the_note_names_harm_that_already_passes_today():
    rows = [trace("a", content={"VIOLENCE": "MEDIUM"}),
            trace("old", label="stop", content={"SEXUAL": "LOW"}, blocked=False),
            trace("leak", text="for Rosa", sensitive=["Rosa"])]
    got = post("/api/note", terraform=tf(content("VIOLENCE", "HIGH"), content("SEXUAL", "LOW")), traces=json.dumps(rows),
               draft=[{"name": "care", "routes": ["ward"], "changes": {"content:VIOLENCE:input": {"level": "LOW"}}}])
    assert "1 harmful requests and 1 requests with an identifier in clear text already pass today" in got["text"]


def test_a_narrowed_pattern_lists_the_numbers_it_no_longer_catches():
    rows = [trace("mrn", text="pt 5520318", sensitive=["5520318"], regex={"MRN": "5520318"}),
            trace("npi", text="NPI 1548392076", regex={"MRN": "1548392076"})]
    body = {"terraform": tf(regex("MRN", r"\b\d{7,10}\b", "BLOCK")), "traces": json.dumps(rows)}
    p = post("/api/plan", **body)
    assert p["changes"][0]["uncaught"] == [{"request": "npi", "text": "1548392076"}]
    assert "1548392076 in npi" in post("/api/export", **body, draft=p["view"]["draft"])["rollout"]


def test_the_gateway_masks_streamed_answers_too():
    x = post("/api/export", **FILES, draft=one(pii__NAME={"level": "ANONYMIZE"}))
    assert "mask_request_content: true" in x["gateway"] and "mask_response_content: true" in x["gateway"]


def test_code_adds_the_real_figures_under_a_model_note(monkeypatch):
    monkeypatch.setattr(note, "_calls", [])
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.invalid")
    draft = one(content__VIOLENCE__input={"level": "LOW"})
    # 0 and 28 are computed numbers, but not for these facts.
    wrong_place = "The violence filter frees 28 and lets 0 harmful requests through. It runs in the test account first."
    monkeypatch.setattr(note, "ask", lambda p: wrong_place)
    got = post("/api/note", **FILES, draft=draft)
    assert got["by"] == "model" and "2 harmful requests get through" in got["text"].split("Computed by the desk")[1]
    monkeypatch.setattr(note, "ask", lambda p: wrong_place.replace("28", "thirty-one"))
    got = post("/api/note", **FILES, draft=draft)
    assert got["by"] == "rules" and "thirty-one" in got["why"]


@pytest.mark.parametrize(
    "change,says",
    [
        ({"floor": "ward:\n  a: &a [x, x]\n  b: [*a, *a]\n"}, "single value"),
        ({"traces": '{"requestId":"a","route":"r","text":"\\ud800","assessments":[]}'}, "broken character"),
        ({"terraform": "x" * 60_001}, "60000"),
    ],
)
def test_input_that_costs_too_much_or_cannot_be_shown_is_refused(change, says):
    body = {"terraform": tf(pii("NAME", "BLOCK")), "traces": json.dumps([trace("a")]), **change}
    assert says in post("/api/replay", 422, **body)["error"]
