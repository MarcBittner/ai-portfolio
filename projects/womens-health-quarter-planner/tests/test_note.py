import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from quarter_planner import main, note

PLAN = {
    "bottleneck": "Clinical review",
    "decisions": [
        {"kind": "stop", "names": ["Symptom journal redesign"], "text": "Stop Symptom journal redesign",
         "reason": "Its beta shows nothing worth shipping. It gives back 72 hours of Clinical review."},
        {"kind": "narrow", "names": ["Perimenopause check-in"],
         "text": "Use the narrower wording for Perimenopause check-in", "reason": "No agency submission."},
    ],
    "ships": ["Irregular cycle estimates", "Perimenopause check-in"],
    "misses": [{"name": "Pregnancy week insights", "why": "Waits 3 weeks for Clinical review."}],
}
GOOD = ("Our limit this quarter is Clinical review, not engineering. We stop Symptom journal redesign because its beta "
        "showed no benefit to members. Perimenopause check-in goes out with narrower wording. Pregnancy week insights "
        "will not ship in the quarter, and we should tell its partners today.")


def facts() -> note.Facts:
    return note.Facts(**PLAN)


def test_a_true_note_passes():
    assert note.problem(GOOD, facts()) == ""


@pytest.mark.parametrize("bad, why", [
    (GOOD + " This helps 95,000 members.", "figure"),
    (GOOD + " It saves twelve weeks.", "figure"),
    (GOOD.replace("Symptom journal redesign", "one project"), "Symptom journal redesign"),
    (GOOD.replace("Pregnancy week insights will not ship", "Pregnancy week insights will ship"), "Pregnancy"),
    (GOOD + " Pregnancy week insights goes live this quarter.", "Pregnancy"),
    (GOOD + " Perimenopause check-in detects early menopause.", "medical"),
    (GOOD + " Success is guaranteed.", "promise"),
    ("", "empty"),
    (GOOD * 6, "long"),
])
def test_untrue_notes_are_refused(bad, why):
    assert why in note.problem(bad, facts())


def test_a_digit_inside_a_launch_name_is_not_a_figure():
    plan = json.loads(json.dumps(PLAN).replace("Pregnancy week insights", "Pregnancy 2.0"))
    assert note.problem(GOOD.replace("Pregnancy week insights", "Pregnancy 2.0"), note.Facts(**plan)) == ""


def test_the_rule_based_note_names_every_decision_and_miss():
    text = note.plain(facts())
    for name in ("Symptom journal redesign", "Perimenopause check-in", "Pregnancy week insights", "Clinical review"):
        assert name in text


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    main.calls.clear()
    return TestClient(main.app)


def gateway(monkeypatch, handler):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test")
    real = httpx.AsyncClient
    monkeypatch.setattr(note.httpx, "AsyncClient", lambda **k: real(transport=httpx.MockTransport(handler), **k))


def reply(text, **extra):
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}], **extra})


def test_without_a_model_the_note_is_rule_based_and_says_so(client):
    d = client.post("/api/note", json=PLAN).json()
    assert d["source"] == "rules" and "No model" in d["why"]


def test_a_good_draft_is_shown_as_the_models(client, monkeypatch):
    gateway(monkeypatch, lambda r: reply(GOOD))
    d = client.post("/api/note", json=PLAN).json()
    assert d["source"] == "model" and d["text"] == GOOD


def test_a_draft_that_fails_the_check_is_replaced_and_the_reason_shown(client, monkeypatch):
    gateway(monkeypatch, lambda r: reply(GOOD + " Members gain 40%."))
    d = client.post("/api/note", json=PLAN).json()
    assert d["source"] == "rules" and "figure" in d["why"] and "40%" not in d["text"]


@pytest.mark.parametrize("answer", [
    httpx.Response(500), httpx.Response(200, text="<html>"), httpx.Response(200, json={"choices": []}),
    httpx.Response(200, json=[]), reply(None), reply(GOOD, x_tier="offline"),
])
def test_a_broken_model_never_breaks_the_page(client, monkeypatch, answer):
    gateway(monkeypatch, lambda r: answer)
    r = client.post("/api/note", json=PLAN)
    assert r.status_code == 200 and r.json()["source"] == "rules"


def test_a_model_that_times_out(client, monkeypatch):
    def slow(request):
        raise httpx.ReadTimeout("slow", request=request)
    gateway(monkeypatch, slow)
    assert client.post("/api/note", json=PLAN).json()["source"] == "rules"


def test_a_model_that_drips_its_answer_is_cut_off(client, monkeypatch):
    async def drip(request):
        await asyncio.sleep(5)
        return reply(GOOD)
    gateway(monkeypatch, drip)
    monkeypatch.setattr(note, "SECONDS", 0.05)
    assert client.post("/api/note", json=PLAN).json()["source"] == "rules"


def test_the_hourly_cap_falls_back_to_rules(client, monkeypatch):
    gateway(monkeypatch, lambda r: reply(GOOD))
    monkeypatch.setattr(main, "CALLS_PER_HOUR", 1)
    assert client.post("/api/note", json=PLAN).json()["source"] == "model"
    assert client.post("/api/note", json=PLAN).json()["source"] == "rules"


def test_wrong_input_is_refused(client):
    assert client.post("/api/note", json={"ships": "x"}).status_code == 422
    assert client.post("/api/note", json=PLAN | {"ships": ["x" * 500]}).status_code == 422
    assert client.get("/health").json() == {"status": "ok"}
