import pytest
from fastapi.testclient import TestClient

from contribboard import agent, lineage, llm, pipeline
from contribboard.api import app


@pytest.mark.parametrize("scenario", ["redelivery", "crash"])
def test_replayed_events_inflate_money_without_idempotent_writes(scenario):
    bad = pipeline.run(scenario, False)
    assert bad["duplicates"] > 0 and bad["drift_cents"] > 0
    good = pipeline.run(scenario, True)
    assert good["duplicates"] == 0 and good["drift_cents"] == 0
    assert good["redundant_skipped"] > 0


def test_surge_breaks_freshness_unless_tasks_scale():
    bad = pipeline.run("surge", False)
    good = pipeline.run("surge", True)
    assert bad["peak_lag_min"] > bad["slo_min"] and bad["pending"] > 0
    assert good["peak_lag_min"] <= good["slo_min"] and good["pending"] == 0
    assert max(good["task_series"]) <= pipeline.MAX_TASKS


@pytest.mark.parametrize("safeguards", [True, False])
def test_steady_hour_is_clean(safeguards):
    r = pipeline.run("steady", safeguards)
    assert (r["duplicates"], r["drift_cents"], r["pending"]) == (0, 0, 0)


def test_unclassified_column_is_held_or_leaks():
    held = lineage.board("new_column", True)
    assert held["held"] == [lineage.NEW_COLUMN] and not held["leaks"]
    assert held["columns"][-1]["path"] == lineage.STAGES[:1]
    assert len(lineage.board("new_column", False)["leaks"]) == 3


@pytest.mark.parametrize("scenario,safeguards,cause", [
    ("redelivery", False, "duplicate_load"), ("crash", False, "duplicate_load"),
    ("surge", False, "loader_behind"), ("new_column", False, "pii_exposed"),
    ("surge", True, "healthy"), ("steady", False, "healthy"),
])
def test_findings_come_from_measurements(scenario, safeguards, cause):
    got = agent.findings(pipeline.run(scenario, safeguards),
                         lineage.board(scenario, safeguards))
    assert got == cause


def _model(monkeypatch, text):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": text, "tier": "test"})


def test_wrong_model_triage_is_rejected(monkeypatch):
    _model(monkeypatch, '{"cause": "healthy", "why": "looks fine"}')
    r = agent.triage("redelivery", False)
    assert not r["accepted"] and r["verified_cause"] == "duplicate_load"


def test_ai_agent_never_reads_an_ssn(monkeypatch):
    _model(monkeypatch, '{"tool": "participant_rows"}')
    for safeguards in (True, False):
        rows = agent.ask("show ssn", "ai_agent", "steady", safeguards)["rows"]
        assert {r["ssn"] for r in rows} == {"[withheld]"}
    finance = agent.ask("show ssn", "finance", "steady", True)["rows"]
    assert all(r["ssn"].startswith("***-**-") for r in finance)


def test_invented_tool_and_writes_are_refused(monkeypatch):
    _model(monkeypatch, '{"tool": "run_sql"}')
    assert agent.ask("anything", "analyst", "steady", True)["tool"] == "refuse"
    _model(monkeypatch, '{"tool": "totals_by_employer"}')
    assert agent.ask("delete the rows", "analyst", "steady", True)["rows"] == []


def test_api_works_with_no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = TestClient(app)
    assert c.get("/health").json() == {"ok": True}
    assert c.get("/").status_code == 200
    assert c.post("/api/run", json={"scenario": "crash", "safeguards": False}).status_code == 200
    assert c.post("/api/triage", json={"scenario": "surge"}).json()["source"] == "rules"
    r = c.post("/api/ask", json={"question": "total by employer", "role": "analyst"}).json()
    assert r["tool"] == "totals_by_employer" and len(r["rows"]) == 6
    assert c.post("/api/run", json={"scenario": "nope"}).status_code == 422
