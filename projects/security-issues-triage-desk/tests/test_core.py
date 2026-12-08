from fastapi.testclient import TestClient

from triagedesk import api, gateway, rubric
from triagedesk.data import ISSUES, SAMPLES

BY = {i["id"]: i for i in ISSUES}


def test_samples_land_in_expected_tiers():
    tiers = [rubric.triage(s)["tier"] for s in SAMPLES]
    assert tiers == ["Critical", "Low", "High"]


def test_reporter_priority_adjustment():
    t = rubric.triage(SAMPLES[1])
    assert t["reporter_priority"] == "High" and t["action"] == "lower" and t["sla_days"] == 180
    assert rubric.triage(SAMPLES[0])["action"] == "raise"


def test_due_date_set_from_tier():
    assert rubric.triage(SAMPLES[0])["due"] == "2026-12-08"


def test_gate_flags_weak_tickets_only():
    assert rubric.analysis_gate(BY["SEC-104"])["missing"] == ["root_cause", "remediation", "impacted", "acceptance"]
    assert rubric.analysis_gate(BY["SEC-112"])["missing"] == ["root_cause", "remediation", "impacted", "acceptance"]
    assert rubric.analysis_gate(BY["SEC-101"])["ready"]
    ready = [i["id"] for i in ISSUES if rubric.analysis_gate(i)["ready"]]
    assert len(ready) == 10


def test_escalation_triggers():
    esc = {(e["id"], e["trigger"]): e["to"] for e in rubric.escalations(ISSUES)}
    assert esc[("SEC-101", "overdue Critical")] == "ELT Sponsor"
    assert esc[("SEC-103", "unlogged slippage")] == "Trust & Assurance Leadership"
    assert esc[("SEC-102", "non-acceptance")] == "Assignee's Manager"
    assert ("SEC-106", "unlogged slippage") not in esc
    assert not any(e["id"] in ("SEC-108", "SEC-111") for e in rubric.escalations(ISSUES))


def test_hygiene_finds_duplicate_and_missing_owner():
    h = rubric.hygiene(ISSUES)
    assert any({d["a"], d["b"]} == {"SEC-101", "SEC-104"} for d in h["duplicates"])
    assert {"id": "SEC-104", "missing": ["owner", "due date"]} in h["missing_fields"]


def test_guardrails_only_cloud_issues():
    g = {c["id"]: c["guardrail"] for c in rubric.guardrail_candidates(ISSUES)}
    assert set(g) == {"SEC-101", "SEC-104", "SEC-106", "SEC-107", "SEC-110"}
    assert g["SEC-106"] and g["SEC-110"] and "encryption" in g["SEC-107"]


def test_metrics_consistent():
    m = rubric.metrics(ISSUES)
    assert m["open"] + m["closed"] == len(ISSUES)
    assert sum(m["open_by_tier"].values()) == m["open"]


def test_figure_check():
    ok, _ = rubric.numbers_ok("10 open and 3 overdue", {"10", "3"})
    assert ok
    ok, why = rubric.numbers_ok("12 open", {"10"})
    assert not ok and "12" in why
    assert not rubric.ids_ok("see SEC-999", {"SEC-104"})[0]


def _client(monkeypatch, reply=None, tier="fallback"):
    def fake(system, prompt, visitor="", max_tokens=90):
        if reply is None:
            raise RuntimeError("gateway unreachable")
        return {"text": reply, "tier": tier, "label": "", "model": "m", "ms": 5}
    monkeypatch.setattr(gateway, "chat", fake)
    return TestClient(api.app)


def test_api_basics(monkeypatch):
    c = _client(monkeypatch)
    assert c.get("/health").json()["status"] == "ok"
    assert "Security issues triage desk" in c.get("/").text
    assert len(c.get("/api/board").json()["issues"]) == len(ISSUES)
    assert c.get("/api/issue/NOPE").status_code == 404


def test_triage_endpoint_with_model_rejecting_invented_figure(monkeypatch):
    body = {**{k: v for k, v in SAMPLES[0].items() if k != "label"}, "use_model": True}
    c = _client(monkeypatch, reply="This is a 100 out of 100 and costs 4242 dollars.")
    r = c.post("/api/triage", json=body).json()
    assert r["rationale"]["drafted_by"] == "template" and "4242" in r["rationale"]["rejected_draft"]
    c = _client(monkeypatch, reply="Critical because the bucket is public and holds regulated data; due 2026-12-08.")
    assert c.post("/api/triage", json=body).json()["rationale"]["drafted_by"] == "model (fallback tier)"


def test_gate_message_falls_back_without_gateway(monkeypatch):
    c = _client(monkeypatch)
    r = c.post("/api/gate/SEC-112", json={"use_model": True}).json()
    assert not r["ready"] and r["message"]["drafted_by"] == "template" and "unreachable" in r["message"]["note"]


def test_offline_tier_not_presented_as_model(monkeypatch):
    c = _client(monkeypatch, reply="anything", tier="offline")
    r = c.post("/api/rollup", json={"use_model": True}).json()
    assert r["narrative"]["drafted_by"] == "template"
