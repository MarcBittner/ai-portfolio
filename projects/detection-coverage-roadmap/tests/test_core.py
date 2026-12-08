import pytest
from fastapi.testclient import TestClient

from covroad import data, draft, engine, evaluate, model, roadmap
from covroad.api import app, store

READY = {s: "ready" for s in data.SOURCES}


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    store.reset()


def failed(result):
    return {c["name"] for c in result["checks"] if not c["ok"]}


@pytest.mark.parametrize("technique", [t["id"] for t in data.TECHNIQUES])
def test_every_template_clears_the_gate(technique):
    result = engine.gate(draft.template(technique), READY)
    assert result["passed"], failed(result)


def test_gate_refuses_pinned_actor_and_missing_source():
    rule = draft.template("T1562.008")
    rule["where"].append({"field": "actor", "op": "eq", "value": "svc-report"})
    assert {"Behaviour, not a named indicator", "Fires on the evasion variant"} <= failed(engine.gate(rule, READY))
    statuses = {s: v[2] for s, v in data.SOURCES.items()}
    assert "Telemetry ready" in failed(engine.gate(draft.template("T1657"), statuses))


def test_hostile_field_and_value_never_reach_sql_as_code():
    rule = draft.template("T1611")
    rule["where"][0]["field"] = "1=1; DROP TABLE events; --"
    assert not engine.gate(rule, READY)["passed"]
    rule = draft.template("T1611")
    rule["where"][0]["value"] = "x' OR '1'='1"
    assert engine.run(rule, data.baseline_events()) == []


def test_claimed_coverage_exceeds_proven():
    rows = engine.coverage(engine.load_rules(), {s: v[2] for s, v in data.SOURCES.items()})
    states = {r["technique"]: r["state"] for r in rows}
    assert states["T1098.001"] == "broken" and states["T1059.004"] == "noisy" and states["T1657"] == "blind"
    summary = engine.summary(rows)
    assert (summary["claimed"], summary["validated"]) == (5, 3)


def test_eval_gate():
    assert evaluate.main() == 0


def test_merge_needs_passing_gate_and_a_human():
    client = TestClient(app)
    made = client.post("/api/draft", json={"technique": "T1562.008"}).json()
    assert made["origin"] == "template" and made["gate"]["passed"]
    assert client.post("/api/merge", json={"rule": made["rule"], "approver": " "}).status_code == 409
    bad = {**made["rule"], "runbook": []}
    assert client.post("/api/merge", json={"rule": bad, "approver": "lead"}).status_code == 409
    state = client.post("/api/merge", json={"rule": made["rule"], "approver": "lead"}).json()
    assert state["summary"]["validated"] == 4


def test_model_rule_gets_one_repair_round(monkeypatch):
    replies = iter(['{"where":[{"field":"nope","op":"eq","value":"x"}],"runbook":["a","b"]}',
                    '{"where":[{"field":"action","op":"in","value":["StopLogging","DeleteTrail"]}],"runbook":["a","b"]}'])
    monkeypatch.setattr(model, "chat", lambda *a, **k: {"text": next(replies), "tier": "fallback", "model": "m", "label": "small model"})
    out = draft.draft("T1562.008", READY, True)
    assert out["origin"] == "model" and [a["passed"] for a in out["attempts"]] == [False, True]


def test_brief_with_invented_figure_is_rejected(monkeypatch):
    assert roadmap.check_brief("Coverage is 99 percent, see T1621.", "3 of 12 T1621") == ["99"]
    monkeypatch.setattr(model, "chat", lambda *a, **k: {"text": "Coverage is 99 percent.", "tier": "free", "model": "m", "label": ""})
    out = TestClient(app).post("/api/brief").json()
    assert out["origin"] == "template" and "99" in out["rejected"]
