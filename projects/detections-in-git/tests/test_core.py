import pytest
from fastapi.testclient import TestClient

from detgit import draft, engine, pipeline, telemetry
from detgit.api import app


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.mark.parametrize("rule", engine.RULES.values(), ids=list(engine.RULES))
def test_every_rule_file_is_valid_and_passes_its_own_tests(rule):
    assert engine.validate(rule) == []
    assert all(t["ok"] for t in engine.unit_tests(rule, rule["tests"]))


def test_pipeline_normalises_four_sources_and_dead_letters_the_broken_record():
    events, dead = pipeline.run(telemetry.day())
    assert {e["source"] for e in events} == {"edr", "ndr", "cloud", "idp"}
    assert [d["raw"]["eventID"] for d in dead] == ["c-broken"]
    assert all("truth" not in e for e in events)


def test_starting_coverage_has_two_gaps_and_some_noise():
    r = engine.replay(engine.RULES)
    assert sorted(c["technique"] for c in r["coverage"] if c["state"] == "no rule") == sorted(draft.GAPS)
    assert len(r["caught"]) == 5
    assert r["false_alerts"] == 5


@pytest.mark.parametrize("change,passes", [("skip_deploy_tool", True), ("servers_only", False), ("higher_threshold", False)])
def test_ci_gate(change, passes):
    rule = engine.rules_for([change], {})[engine.CHANGES[change]["rule"]]
    assert engine.ci(rule, rule["tests"], engine.RULES, noise_must_fall=True)["pass"] is passes


@pytest.mark.parametrize("technique", draft.GAPS)
def test_gap_template_passes_ci(technique):
    d = draft.draft(technique, engine.RULES, use_model=False)
    assert d["ci"]["pass"], d["ci"]


def test_bad_model_draft_is_rejected_and_template_used(monkeypatch):
    monkeypatch.setattr(
        draft.gateway, "chat", lambda *a, **k: {"text": '{"where":[{"field":"password","op":"eq","value":"x"}],"group_by":"src_ip","min_count":1,"window_min":5}', "label": "stub", "tier": "test"}
    )
    d = draft.draft("T1071.004", engine.RULES)
    assert d["source"] == "rule template" and d["rejected"] and d["ci"]["pass"]


def test_good_model_draft_is_used(monkeypatch):
    import json

    monkeypatch.setattr(draft.gateway, "chat", lambda *a, **k: {"text": json.dumps(draft.GAPS["T1021.002"]["template"]), "label": "stub", "tier": "test"})
    assert draft.draft("T1021.002", engine.RULES)["source"].startswith("model")


def test_values_are_bound_never_spliced():
    rule = {**engine.RULES["lsass_dump"], "where": [{"field": "cmdline", "op": "contains", "value": "'; DROP TABLE events;--"}]}
    sql, params = engine.compile_sql(rule)
    assert "DROP" not in sql and "'; DROP TABLE events;--" in params


def test_guided_path_over_http():
    c = TestClient(app)
    v = {"visitor": "t"}
    assert c.get("/health").json()["ok"]
    assert c.get("/api/pipeline").json()["samples"]
    assert c.post("/api/merge", json={**v, "change": "servers_only", "approved": True}).status_code == 409
    assert c.post("/api/merge", json={**v, "change": "skip_deploy_tool"}).status_code == 409
    assert c.post("/api/merge", json={**v, "change": "skip_deploy_tool", "approved": True}).status_code == 200
    for t in draft.GAPS:
        assert c.post("/api/draft", json={**v, "technique": t}).json()["ci"]["pass"]
        assert c.post("/api/merge-draft", json={**v, "technique": t, "approved": True}).status_code == 200
    r = c.post("/api/replay", json=v).json()
    assert r["false_alerts"] == 0 and all(x["state"] == "proven" for x in r["coverage"])
    assert c.post("/api/step", json={**v, "rule": "lsass_dump", "step": 0}).status_code == 409
    assert c.post("/api/step", json={**v, "rule": "lsass_dump", "step": 0, "approved": True}).status_code == 200
