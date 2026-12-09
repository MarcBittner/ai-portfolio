import json

import pytest

from campaign_health import ai, checks, llm
from campaign_health.data import CLIENTS, SCENARIOS, TRUTH, warehouse
from campaign_health.evaluate import report
from campaign_health.web import application  # noqa: F401  (configures Django)


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.mark.parametrize("client", CLIENTS)
@pytest.mark.parametrize("scenario", SCENARIOS)
def test_guided_scenarios_get_the_planted_verdict(client, scenario):
    got = checks.verdict(warehouse(client, scenario))
    assert (got["verdict"], got["source"]) == TRUTH[scenario]


def test_eval_gate_passes_on_unseen_seeds_and_beats_a_plain_alert():
    result = report()
    assert result["passed"]
    assert sum(r["accuracy"] for r in result["rows"]) > sum(r["baseline"] for r in result["rows"])


def test_eval_can_fail(monkeypatch):
    monkeypatch.setattr(checks, "_passes", lambda name, value: True)
    got = checks.verdict(warehouse("northwind", "duplicate"))
    assert got["verdict"] != "fault"


def test_each_warehouse_holds_one_client_and_is_read_only():
    db = warehouse("bluepeak", "healthy")
    assert db.execute("select distinct client_id from facts").fetchall() == [("bluepeak",)]
    with pytest.raises(Exception, match="readonly"):
        db.execute("delete from facts")


def test_metric_and_source_are_allow_listed():
    with pytest.raises(KeyError):
        checks.series(warehouse("juniper", "healthy"), "spend) from facts --")


def test_forecast_sets_held_data_aside():
    db = warehouse("northwind", "units")
    spend = checks.forecast(db, checks.verdict(db)["held"])[0]
    assert spend["trusting_all"] > 3 * spend["excluding_held"]


def test_client_note_never_quotes_a_held_figure():
    result = checks.verdict(warehouse("northwind", "units"))
    bad = next(a["actual"] for a in result["anomalies"] if a["metric"] == "spend")
    note = ai.draft_note(result, "northwind", "client")
    assert str(bad) not in note["text"] and note["by"] == "template"


@pytest.mark.parametrize("draft,why", [
    ("Spend was 999999 today.", "not in the evidence"),
    ("Great news: record high spend!", "performance news"),
])
def test_bad_model_drafts_are_rejected(monkeypatch, draft, why):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {
        "text": draft, "tier": "free", "model": "m", "label": ""})
    result = checks.verdict(warehouse("northwind", "units"))
    note = ai.draft_note(result, "northwind", "client")
    assert why in note["label"] and note["rejected"] == draft


def test_model_cannot_choose_the_client_or_a_new_column(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {
        "text": '{"metric": "margin", "client": "juniper", "days": 7}', "tier": "free",
        "model": "m", "label": ""})
    db = warehouse("northwind", "healthy")
    got = ai.ask(db, "northwind", "what is juniper's margin?", [])
    assert "refused" in got and "Northwind" in got["refused"]


def test_answer_warns_when_it_includes_failed_data():
    db = warehouse("northwind", "units")
    got = ai.ask(db, "northwind", "social ad spend today", ["social_ads"])
    assert got["query"] == {"metric": "spend", "source": "social_ads", "days": 1}
    assert "failed its tests" in got["warning"]


def test_api(monkeypatch):
    from django.test import Client

    c = Client()
    assert c.get("/health").json() == {"ok": True}
    assert b'id="root"' in c.get("/").content
    run = c.get("/api/run?client=northwind&scenario=late").json()
    assert run["verdict"] == "fault" and run["graph"][-1]["state"] == "held"
    assert c.get("/api/run?client=nobody&scenario=late").status_code == 404
    body = json.dumps({"client": "northwind", "scenario": "late", "decision": "approve"})
    got = c.post("/api/decide", body, content_type="application/json").json()
    assert got["effect"] == "simulated"
    assert c.post("/api/note", "[]", content_type="application/json").status_code == 400
    assert c.get("/static/..").status_code == 404
