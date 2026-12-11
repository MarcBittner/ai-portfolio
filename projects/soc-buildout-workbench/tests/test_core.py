import json

import pytest
from fastapi.testclient import TestClient

from pilotdesk import data, engine, evaluate, model, normalize, rules
from pilotdesk.api import app

H = {"x-session": "pytest"}


@pytest.fixture()
def client():
    engine._sessions.clear()
    return TestClient(app)


def onboard_all(c, use_model=False):
    return [c.post("/api/onboard", json={"source": s, "use_model": use_model}, headers=H).json() for s in data.REQUIRED]


def test_generation_is_reproducible_and_plants_three_incidents_each():
    a, b = data.generate("train"), data.generate("train")
    assert [r["timestamp"] for r in a["edr"]] == [r["timestamp"] for r in b["edr"]]
    assert data.incidents(a) == {"T1059.001": 3, "T1110.003": 3, "T1098.001": 3}
    assert data.generate("holdout")["idp"][0] != a["idp"][0]


def test_synonym_mapping_covers_every_required_field():
    for src in data.REQUIRED:
        sample = normalize.sample_record(data.generate()[src])
        m = normalize.deterministic_mapping(src, sample)
        assert normalize.validate_mapping(src, m, sample) == []


@pytest.mark.parametrize("src", list(data.REQUIRED))
def test_wrong_mapping_is_refused(src):
    r = engine.bad_mapping("t-" + src, src)
    assert r["accepted"] is False and r["problems"]
    assert src not in engine.session("t-" + src)["maps"]


def test_mapping_rejects_duplicate_raw_field_and_non_ip():
    sample = normalize.sample_record(data.generate()["idp"])
    m = normalize.deterministic_mapping("idp", sample)
    assert any("same raw field" in p for p in normalize.validate_mapping("idp", {**m, "user": m["action"]}, sample))
    assert any("not an IP" in p for p in normalize.validate_mapping("idp", {**m, "src_ip": "client_userAgent"}, sample))


def test_normalization_values():
    ev = normalize.normalize("idp", data.generate()["idp"], normalize.deterministic_mapping("idp", normalize.sample_record(data.generate()["idp"])))
    assert {e["action"] for e in ev} == {"login"} and {e["outcome"] for e in ev} == {"success", "failure"}
    assert {e["net"] for e in ev} >= {"corp", "vpn", "external"}


def test_rule_validation_refuses_unknown_field_hidden_columns_and_bounds():
    ok = dict(engine.TEMPLATES["password-spray"])
    assert rules.validate(ok) == []
    for bad in ({**ok, "where": [{"field": "_incident", "op": "eq", "value": "x"}]}, {**ok, "window_s": 5}, {**ok, "source": "dns"},
                {**ok, "where": [], "min_count": 2}, {**ok, "where": [{"field": "user", "op": "regex", "value": "a"}]}):
        assert rules.validate(bad)


def test_values_are_bound_not_interpolated():
    rule = {**engine.TEMPLATES["encoded-powershell"], "where": [{"field": "cmdline", "op": "contains", "value": "x'; DROP TABLE events; --"}]}
    s = engine.session("inj")
    engine.onboard("inj", "edr", False, "")
    assert rules.backtest(engine.db(s, "train"), rule, "T1059.001")["alert_count"] == 0
    assert engine.db(s, "train").execute("SELECT COUNT(*) FROM events").fetchone()[0] > 0


def test_renderings_agree_on_conditions():
    r = {**engine.TEMPLATES["password-spray"], "distinct_field": "user", "min_distinct": 10}
    assert 'outcome="failure"' in rules.render_spl(r) and "dc>=10" in rules.render_spl(r)
    assert 'outcome == "failure"' in rules.render_kql(r) and "dcount(user)" in rules.render_kql(r)
    assert "outcome = 'failure'" in rules.render_sql(r) and "COUNT(DISTINCT user) AS d" in rules.render_sql(r)


def test_backtest_matches_hand_count(client):
    onboard_all(client)
    s = engine.session("pytest")
    bt = rules.backtest(engine.db(s, "train"), engine.TEMPLATES["encoded-powershell"], "T1059.001")
    raw = data.generate("train")["edr"]
    hand = {(r["ComputerName"], r["timestamp"] // 600) for r in raw
            if r["ImageFileName"] == "powershell.exe" and "-enc" in r["CommandLine"].lower()}
    assert bt["alert_count"] == len(hand) and bt["incidents_hit"] == 3 and bt["precision"] < 0.7


def test_draft_requires_onboarded_source(client):
    r = client.post("/api/draft", json={"report": "password-spray", "use_model": False}, headers=H).json()
    assert r["needs"] == "idp"


def test_template_draft_then_tune_then_pr_flow(client):
    onboard_all(client)
    d = client.post("/api/draft", json={"report": "encoded-powershell", "use_model": False}, headers=H).json()
    assert d["by"] == "template" and d["technique_id"] == "T1059.001" and set(d["renders"]) == {"sql", "spl", "kql"}
    refused = client.post("/api/pr", json={"rule": d["rule"], "technique": "T1059.001", "report": "encoded-powershell"}, headers=H).json()
    assert "scorecard is not met" in refused["error"]
    t = client.post("/api/tune", json={"rule": d["rule"], "technique": "T1059.001"}, headers=H).json()
    assert t["holdout"]["precision"] >= 0.9 and t["holdout"]["recall"] >= 0.8
    assert t["train"]["alerts"] and "ids" not in t["train"]["alerts"][0] and "ids" not in t["holdout"]["alerts"][0]
    p = client.post("/api/pr", json={"rule": t["rule"], "technique": "T1059.001", "report": "encoded-powershell"}, headers=H).json()
    assert p["preview_only"] and p["scorecard"]["pass"] and any(f.endswith(".yml") for f in p["files"])
    assert "ccmexec.exe" in "".join(p["files"].values())


def test_tuning_does_not_allowlist_users_or_addresses(client):
    onboard_all(client)
    for key, tpl in engine.TEMPLATES.items():
        t = engine.do_tune("pytest", tpl, engine.REPORTS[key]["technique"])
        assert all(c["field"] in ("parent", "net", "self_target") for c in t["rule"]["where"][len(tpl["where"]):])


def test_eval_gate_passes_and_is_reproducible():
    a, b = evaluate.run(), evaluate.run()
    assert a["pass"] and a == b


class Gateway:
    def __init__(self, text):
        self.text = text

    def __call__(self, system, prompt, visitor="", max_tokens=200):
        return {"text": self.text, "tier": "fallback", "label": "stub"} if self.text is not None else {"error": "gateway unreachable (X)"}


def test_good_model_mapping_is_used(client, monkeypatch):
    sample = normalize.sample_record(data.generate()["edr"])
    good = json.dumps(normalize.deterministic_mapping("edr", sample))
    monkeypatch.setattr(model, "chat", Gateway("Here: " + good))
    r = client.post("/api/onboard", json={"source": "edr", "use_model": True}, headers=H).json()
    assert r["by"] == "model" and r["tier"] == "fallback"


BAD_REPLIES = ["not json at all", '{"ts": "nope"}',
               '{"ts": "timestamp", "host": "ComputerName", "user": "x", "process": "p", "cmdline": "c", "parent": "q"}']


@pytest.mark.parametrize("reply", BAD_REPLIES)
def test_bad_model_mapping_falls_back_with_reason(client, monkeypatch, reply):
    monkeypatch.setattr(model, "chat", Gateway(reply))
    r = client.post("/api/onboard", json={"source": "edr", "use_model": True}, headers=H).json()
    assert r["by"] == "deterministic" and r["accepted"] and "refused" in r["note"]


def test_unreachable_gateway_falls_back(client, monkeypatch):
    monkeypatch.setattr(model, "chat", Gateway(None))
    assert client.post("/api/onboard", json={"source": "idp", "use_model": True}, headers=H).json()["by"] == "deterministic"
    onboard_all(client)
    d = client.post("/api/draft", json={"report": "password-spray", "use_model": True}, headers=H).json()
    assert d["by"] == "template" and "unreachable" in d["note"]


def test_model_rule_accepted_only_when_it_finds_the_incident(client, monkeypatch):
    onboard_all(client)
    good = {"technique": "T1110.003", "rule": {**engine.TEMPLATES["password-spray"], "min_count": 8}}
    monkeypatch.setattr(model, "chat", Gateway(json.dumps(good)))
    d = client.post("/api/draft", json={"report": "password-spray", "use_model": True}, headers=H).json()
    assert d["by"] == "model" and d["rule"]["min_count"] == 8
    wrong = {"technique": "T1059.001", "rule": engine.TEMPLATES["password-spray"]}
    monkeypatch.setattr(model, "chat", Gateway(json.dumps(wrong)))
    d = client.post("/api/draft", json={"report": "password-spray", "use_model": True}, headers=H).json()
    assert d["by"] == "template" and "refused" in d["note"]
    monkeypatch.setattr(model, "chat", Gateway(json.dumps({"technique": "T9999", "rule": engine.TEMPLATES["password-spray"]})))
    assert "not a known ATT&CK id" in client.post("/api/draft", json={"report": "password-spray", "use_model": True}, headers=H).json()["note"]


def test_free_text_report_picks_the_closest_template(client):
    onboard_all(client)
    d = client.post("/api/draft", json={"text": "keeps trying passwords against many accounts, failed sign-in", "use_model": False}, headers=H).json()
    assert d["report"] == "password-spray"


def test_sessions_are_isolated(client):
    client.post("/api/onboard", json={"source": "edr", "use_model": False}, headers={"x-session": "a"})
    assert client.get("/api/status", headers={"x-session": "b"}).json()["onboarded"] == {}


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "In-house SOC build-out workbench" in client.get("/").text
