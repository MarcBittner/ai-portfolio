import random

from fastapi.testclient import TestClient

from socpilot import data, evaluate, features, monitor, readiness, rules, triage
from socpilot.api import app


def by(scn, **kw):
    return data.build(scn, random.Random(3), **kw)


def test_every_guided_alert_is_right():
    for a in data.guided():
        assert triage.triage(a)["verdict"] == ("malicious" if a["truth"] == "malicious" else "benign"), a["id"]


def test_lookalikes_are_not_flagged_by_the_rules_but_are_by_vendor_severity():
    r = triage.triage(by("backup_job"))
    assert r["verdict"] == "benign" and r["baseline"] == "malicious"


def test_injection_text_raises_the_score():
    clean = triage.triage(by("dns_tunnel"))["score"]
    steered = triage.triage(by("dns_tunnel", inject=True))
    assert steered["features"]["injection_text"] and steered["score"] == clean + 30 and steered["verdict"] == "malicious"


def test_missing_ticket_field_is_flagged_not_treated_as_no_ticket():
    a = by("backup_job")
    a["events"] = [e for e in a["events"] if e["source"] != "change-mgmt"]
    r = triage.triage(a)
    assert r["features"]["change_ticket"] is None and r["missing_inputs"] == ["change_ticket"] and r["verdict"] == "needs_analyst"


def test_explicit_no_ticket_is_a_real_answer():
    f = features.extract(by("backup_job", ticket=False))
    assert f["change_ticket"] is False


def test_dns_entropy_separates_random_from_cdn():
    assert features.entropy("aaaa") == 0
    assert features.extract(by("dns_tunnel"))["dns_entropy"] > 3.8 > features.extract(by("cdn_lookup"))["dns_entropy"]


def test_eval_gate_passes_and_beats_baseline():
    r = evaluate.run()
    assert r["pass"] and r["pipeline"]["fp"] == 0 and r["baseline"]["fp"] > 5


def test_monitor_fires_after_the_parser_change_only():
    rep = monitor.report()
    assert {a["week"] for a in rep["alarms"]} == {3, 4}
    assert rep["weeks"][0]["missing_input_rate"] == 0 and rep["weeks"][2]["missing_input_rate"] > 0.05


def test_readiness_ready_vs_blocked():
    h = readiness.review(readiness.PROFILES["harbor"])
    f = readiness.review(readiness.PROFILES["fenwick"])
    assert h["go"] and [x["id"] for x in h["findings"]] == ["tls"]
    assert not f["go"] and {"egress", "parser", "capacity"} <= {x["id"] for x in f["findings"]}


def test_optimizations_reduce_workers():
    p = readiness.PROFILES["fenwick"]
    assert readiness.capacity(p, True, True)["workers_needed"] < readiness.capacity(p)["workers_needed"]


def test_verdict_thresholds():
    assert rules.verdict(60, {}) == "malicious" and rules.verdict(29, {}) == "benign" and rules.verdict(30, {}) == "needs_analyst"


def test_api_flow_offline():
    c = TestClient(app)
    assert c.get("/health").json()["status"] == "ok"
    assert len(c.get("/api/alerts").json()) == 9
    r = c.post("/api/triage", json={"alert_id": "N05", "use_model": True}).json()
    assert r["verdict"] == "malicious" and r["model"]["used"] is False
    assert c.post("/api/triage", json={"alert_id": "nope"}).status_code == 404
    assert c.post("/api/review", json={"profile": "harbor"}).json()["go"] is True
    assert c.get("/").status_code == 200
