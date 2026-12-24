import json
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from fastapi.testclient import TestClient
from helpers import otlp, span

from budgetdesk import main, record, sample
from budgetdesk.main import app

client = TestClient(app)
CHAT = "model-gateway/chat atlas-large"
SCOPED = {"kind": "timeout", "step": CHAT, "ms": 3250, "journey": "Clear to close check"}
EARLY = {"kind": "early", "step": "title-rules/check open requirements"}
SMALL = {"kind": "model", "step": "extraction/read wire instructions", "model": "atlas-small"}


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def post(path, **body):
    return client.post(path, json=body)


def test_the_fast_plan_with_the_unproven_model_is_refused():
    r = post("/api/analyse", changes=[SCOPED | {"ms": 2750}, SMALL]).json()
    assert r["journeys"][0]["time"] == "holds" and r["verdict"] == "refused"
    assert r["budget_totals"] == {}


def test_two_visitors_with_different_plans_do_not_see_each_other():
    with ThreadPoolExecutor(8) as pool:
        plans = [[], [SCOPED, EARLY]] * 8
        verdicts = list(pool.map(lambda c: post("/api/analyse", changes=c).json()["verdict"], plans))
    assert verdicts == ["no", "go"] * 8


def test_own_traces_get_a_starter_file_that_loads():
    traces = otlp(*[s for i in range(80) for s in (span("r", "", "web/o: {x}", 0, 100 + i, trace=f"t{i}"),
                                                   span("a", "r", "ai/read", 5, 50, trace=f"t{i}", model="m"))])
    assert "web/o: {x}" in post("/api/analyse", traces=traces).json()["error"]
    text = post("/api/starter", traces=traces).json()["standards"]
    r = post("/api/analyse", traces=traces, standards=text).json()
    assert r["journeys"][0]["n"] == 80


def test_wrong_input_gets_422_and_a_sentence():
    for r in (client.post("/api/analyse", content=b"{"), client.post("/api/analyse", content=b"[]"),
              post("/api/analyse", traces=5), post("/api/analyse", traces="nope"), post("/api/analyse", changes="x"),
              client.post("/api/analyse", content=b" " * 9_000_001)):
        assert r.status_code == 422 and r.json()["error"].endswith(".")


def test_large_files_past_the_limit_are_asked_to_wait_and_the_slot_comes_back(monkeypatch):
    big = json.dumps({"traces": sample.traces_text()})
    monkeypatch.setattr(main.Slots, "held", main.MAX_LARGE)
    assert client.post("/api/analyse", content=big).status_code == 429
    monkeypatch.setattr(main.Slots, "held", 0)
    assert client.post("/api/analyse", content=big).status_code == 200
    assert client.post("/api/analyse", content=b" " * 9_000_001).status_code == 422
    assert main.Slots.held == 0


def answers(text):
    return lambda *a: (text, "test model")


GOOD = ("The plan goes ahead. AI platform gives up on the model call after 3.25 s for Clear to close check only. "
        "Order desk starts the rules check early. Late requests fall from 27 of 320 to 5 of 320.")


def result(changes):
    return post("/api/analyse", changes=changes).json()


def test_a_note_that_agrees_with_the_replay_is_shown():
    n = record.note(result([SCOPED, EARLY]), chat=answers(GOOD))
    assert (n["written_by"], n["text"]) == ("model", GOOD)


@pytest.mark.parametrize("text, why", [(GOOD.replace("3.25 s", "3 s"), "figure"), (GOOD.replace("5 of", "4 of"), "figure"),
                                       (GOOD.replace("3.25 s", "3.25%"), "figure"),
                                       (GOOD.replace("Order desk", "Another team"), "Order desk"),
                                       (GOOD.replace("goes ahead", "does not go ahead"), "decision"), ("", "empty")])
def test_a_note_that_does_not_is_replaced(text, why):
    n = record.note(result([SCOPED, EARLY]), chat=answers(text))
    assert n["written_by"] == "rules" and why in n["check"]
    assert "goes ahead" in n["text"]


def test_a_note_cannot_wave_a_refused_plan_through():
    n = record.note(result([SMALL]), chat=answers("The plan goes ahead. Extraction AI may switch."))
    assert n["written_by"] == "rules" and "does not go ahead" in n["text"] and "176 of 200" in n["text"]


def test_a_dead_or_odd_model_leaves_a_record_written_by_rules(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = post("/api/record", changes=[SCOPED, EARLY])
    assert r.status_code == 200 and r.json()["note"]["check"] == "The model did not answer"
    for odd in ({}, [], {"choices": []}, {"choices": [{"message": {"content": None}}]}, {"x_tier": "offline"}):
        monkeypatch.setattr(httpx, "post", lambda *a, odd=odd, **k: httpx.Response(
            200, json=odd, request=httpx.Request("POST", "http://x")))
        assert post("/api/record", changes=[]).json()["note"]["written_by"] == "rules"


def test_the_record_lists_owners_budgets_and_when_to_go_back():
    text = post("/api/record", changes=[SCOPED, EARLY]).json()["markdown"]
    assert text.startswith("# Decision record: GO")
    for part in ("**AI platform**: Give up", "**Order desk**: Start", "27 of 320 | 5 of 320 | 9", "10 or more of the next"):
        assert part in text


def test_the_rule_written_note_passes_its_own_check():
    for plan in ([], [SMALL], [SCOPED, EARLY]):
        r = result(plan)
        assert record.problem(record.plain_note(r), r) == ""


def test_the_sample_is_the_same_after_a_restart():
    first = sample.traces_text()
    sample.traces_text.cache_clear()
    assert sample.traces_text() == first and len(json.loads(first)["resourceSpans"]) == 7


@pytest.mark.parametrize("plan, text", [
    ([SMALL], "The plan goes ahead. Extraction AI may switch. An earlier version was refused."),
    ([SMALL], "The plan was not approved at first, but Extraction AI goes ahead now."),
    ([SCOPED, EARLY], "AI platform and Order desk have been asked, and we are rejecting it.")])
def test_a_note_must_state_the_decision_and_not_its_opposite(plan, text):
    n = record.note(result(plan), chat=answers(text))
    assert n["written_by"] == "rules" and "decision" in n["check"]


def test_an_empty_standards_file_is_not_taken_for_the_sample():
    r = post("/api/analyse", standards="")
    assert r.status_code == 422 and "sections" in r.json()["error"]


def test_a_name_with_a_bar_keeps_the_table_whole():
    traces = otlp(*[s for i in range(80) for s in (span("r", "", "web/a|b", 0, 100, trace=f"t{i}"),
                                                   span("a", "r", "ai/read", 5, 50, trace=f"t{i}"))])
    text = post("/api/starter", traces=traces).json()["standards"]
    rows = post("/api/record", traces=traces, standards=text).json()["markdown"].splitlines()
    assert any(r.startswith("| web/a\\|b | 95%") for r in rows)


def test_the_record_says_the_plan_was_chosen_on_the_requests_it_is_judged_on():
    assert "same requests" in post("/api/record", changes=[SCOPED, EARLY]).json()["markdown"]
