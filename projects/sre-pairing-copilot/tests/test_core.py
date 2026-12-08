import pytest
from fastapi.testclient import TestClient

from sre_pairing import evaluate, iac, incident, jvm, model, narrate, scenarios
from sre_pairing.api import app

client = TestClient(app)


def test_every_scenario_is_classified_as_labelled():
    for sid, sc in scenarios.SCENARIOS.items():
        r = incident.analyse(sid)
        assert (r["incident"], r["category"], r["first_service"]) == (sc["truth"]["incident"], sc["truth"]["category"], sc["truth"]["first_service"])


def test_scanner_noise_abstains_and_has_no_budget_or_postmortem():
    r = incident.analyse("bot-noise")
    assert not r["incident"] and r["budget"] is None and r["postmortem"] is None


def test_bad_deploy_freezes_releases_and_names_the_deploy():
    r = incident.analyse("bad-deploy")
    assert r["budget"]["freeze"] and r["budget"]["would_page"]
    assert any("v2026.12.08-3" in f["text"] for f in r["facts"])


def test_hot_tenant_is_not_a_page_but_is_flagged_as_one_tenant():
    r = incident.analyse("hot-tenant")
    assert not r["budget"]["would_page"] and r["category"] == "capacity-hot-tenant"


def test_burn_rate_math():
    rows = [{"m": i, "req": 1000, "err": 10} for i in range(10)]
    assert incident.burn(rows, 9, 5, 0.999) == pytest.approx(10.0)


def test_timeline_is_ordered_and_has_onset_and_recovery():
    kinds = [t["kind"] for t in incident.analyse("bad-deploy")["timeline"]]
    assert "onset" in kinds and "recovered" in kinds
    times = [t["t"] for t in incident.analyse("bad-deploy")["timeline"]]
    assert times == sorted(times)


def test_summary_validator():
    assert incident._summary_ok("A bad release made the dealer-api service return errors for some tenants.", "dealer-api") is None
    assert incident._summary_ok("The dealer-api failed for 200 tenants in this window of time.", "dealer-api") == "contains digits"
    assert incident._summary_ok("Something broke in the platform in some way or other today.", "dealer-api") == "does not name the service"


def test_samples_match_labels():
    for v in jvm.SAMPLES.values():
        assert sorted(f["id"] for f in jvm.analyse(v["text"])["findings"]) == v["expect"]
    for v in iac.SAMPLES.values():
        assert sorted(f["id"] for f in iac.review(v["text"])["findings"]) == v["expect"]


def test_gc_parser_rejects_short_input():
    assert not jvm.analyse_gc("hello")["ok"]
    assert not jvm.analyse("")["ok"]


def test_lock_owner_in_network_io_is_found_with_waiter_count():
    r = jvm.analyse(jvm.SAMPLES["threads-contention"]["text"])
    f = r["findings"][0]
    assert f["id"] == "THREAD-LOCK-IO" and f["waiters"] == 8 and f["owner"] == "tenant-config-refresher"


def test_deadlock_cycle():
    f = jvm.analyse(jvm.SAMPLES["threads-deadlock"]["text"])["findings"]
    assert [x["id"] for x in f] == ["THREAD-DEADLOCK"] and set(f[0]["threads"]) == {"order-writer", "inventory-sync-worker"}


def test_xray_wildcard_resource_is_allowed_but_s3_is_not():
    ok = '+resource "aws_iam_role_policy" "a" {\n+  p = jsonencode({ Statement = [{ Action = ["xray:PutTraceSegments"], Resource = "*" }] })\n+}\n'
    bad = ok.replace("xray:PutTraceSegments", "s3:PutObject")
    assert iac.review(ok)["findings"] == []
    assert [f["id"] for f in iac.review(bad)["findings"]] == ["IAM-WILDCARD-RESOURCE"]


def test_alarm_in_same_diff_clears_missing_alarm():
    base = '+resource "aws_sqs_queue" "q" {\n+  name = "q"\n+}\n'
    assert [f["id"] for f in iac.review(base)["findings"]] == ["ALARM-MISSING"]
    alarm = base + '\n+resource "aws_cloudwatch_metric_alarm" "a" {\n+  dimensions = { QueueName = aws_sqs_queue.q.name }\n+}\n'
    assert iac.review(alarm)["findings"] == []


def test_cost_is_computed_not_guessed():
    r = iac.review(iac.SAMPLES["cost-surprise"]["text"])
    inst = next(f for f in r["findings"] if f["id"] == "COST-INSTANCE")
    assert inst["usd_month"] == round(0.768 * 730 * 6)


def test_iac_rejects_text_without_resources():
    assert not iac.review("just words")["ok"]


def test_eval_gate_passes():
    r = evaluate.run()
    assert r["passed"] and all(c["ok"] for c in r["incidents"]) and all(c["ok"] for c in r["cases"])


def test_first_look_accepts_real_id_and_rejects_invented(monkeypatch):
    res = iac.review(iac.SAMPLES["risky-service"]["text"])
    monkeypatch.setattr(model, "chat", lambda *a, **k: {"text": '{"first":"SECRET-IN-CODE","why":"live credential"}', "tier": "fallback", "model": "m", "label": "small"})
    assert narrate.first_look(res)["first"] == "SECRET-IN-CODE"
    monkeypatch.setattr(model, "chat", lambda *a, **k: {"text": '{"first":"MADE-UP","why":"x"}', "tier": "fallback", "model": "m", "label": "small"})
    out = narrate.first_look(res)
    assert out["source"] == "code" and out["first"] == res["findings"][0]["id"]


def test_first_look_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert "no gateway" in narrate.first_look(iac.review(iac.SAMPLES["risky-service"]["text"]))["note"]


def test_model_failure_keeps_template(monkeypatch):
    monkeypatch.setattr(model, "chat", lambda *a, **k: {"error": "URLError", "tier": "error"})
    r = incident.with_summary("bad-deploy", True)
    assert r["summary"]["source"] == "template" and "failed" in r["summary"]["note"]


def test_model_digit_sentence_is_rejected(monkeypatch):
    monkeypatch.setattr(model, "chat", lambda *a, **k: {"text": "The dealer-api broke for 200 tenants after a release.", "tier": "fallback", "model": "m", "label": "small"})
    r = incident.with_summary("bad-deploy", True)
    assert r["summary"]["source"] == "template" and r["model"]["rejected"] == "contains digits"


def test_api_surface():
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/").status_code == 200
    assert len(client.get("/api/overview").json()["scenarios"]) == 5
    assert client.post("/api/incident", json={"scenario": "nope"}).status_code == 404
    assert client.post("/api/jvm", json={}).status_code == 422
    assert client.post("/api/jvm", json={"sample": "gc-leak"}).json()["findings"][0]["id"] == "GC-LEAK"
    assert client.post("/api/iac", json={"sample": "clean"}).json()["verdict"] == "approve"
    assert client.get("/api/samples/iac/nope").status_code == 404
    assert client.get("/api/eval").json()["passed"]
