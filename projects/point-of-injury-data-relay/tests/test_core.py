import copy

from relay import audit, detect, evalrun, fhir, handoff, scenario
from relay.edge import GENESIS, Edge, rec_hash, run_link
from relay.hub import Hub
from relay.sim import trajectory


def test_trajectory_is_deterministic():
    assert trajectory(3, "hemorrhage", 900) == trajectory(3, "hemorrhage", 900)
    assert trajectory(3, "stable", 900)[1] is None


def test_edge_chain_links_and_signs():
    e = Edge("dev-x")
    rs = [e.capture({"ts": t, "hr": 80, "sbp": 120, "spo2": 98, "rr": 16, "temp": 36.8}) for t in (0, 15, 30)]
    assert rs[0]["prev"] == GENESIS
    assert rs[1]["prev"] == rec_hash(rs[0]) and rs[2]["prev"] == rec_hash(rs[1])


def test_outage_queues_then_flushes_in_order():
    readings, _ = trajectory(1, "stable", 600)
    edge, deliveries = run_link("dev-x", readings, (150, 450))
    assert edge.peak_queue == 21
    assert any(len(b) == 21 for _, b in deliveries)
    assert [r["seq"] for _, b in deliveries for r in b] == list(range(len(readings)))


def _hub_with(readings, outage=None):
    hub = Hub()
    _, deliveries = run_link("dev-x", readings, outage)
    for at, batch in deliveries:
        hub.ingest(at, copy.deepcopy(batch))
    return hub, deliveries


def test_clean_sync_verifies():
    readings, _ = trajectory(1, "stable", 600)
    hub, _ = _hub_with(readings, (150, 450))
    rep = hub.report("dev-x", expected=len(readings))
    assert rep["verified"] and rep["accepted"] == len(readings)


def test_duplicate_batch_is_idempotent():
    readings, _ = trajectory(1, "stable", 300)
    hub, deliveries = _hub_with(readings)
    hub.ingest(999, copy.deepcopy(deliveries[-1][1]))
    rep = hub.report("dev-x", expected=len(readings))
    assert rep["duplicates_dropped"] == 1 and rep["verified"]


def test_tampered_record_is_quarantined_and_chain_breaks():
    readings, _ = trajectory(1, "stable", 300)
    _, deliveries = run_link("dev-x", readings, None)
    deliveries[5][1][0]["v"]["spo2"] -= 20
    hub = Hub()
    for at, b in deliveries:
        hub.ingest(at, b)
    rep = hub.report("dev-x", expected=len(readings))
    assert not rep["verified"] and rep["quarantined"][0]["seq"] == 5 and rep["chain_breaks_after"] == [5]
    assert len(hub.accepted("dev-x")) == len(readings) - 1


def test_conflicting_duplicate_quarantined():
    readings, _ = trajectory(1, "stable", 120)
    hub, deliveries = _hub_with(readings)
    forged = copy.deepcopy(deliveries[3][1][0])
    forged["v"]["hr"] += 1
    from relay.edge import device_key, sign
    forged["sig"] = sign(device_key("dev-x"), rec_hash(forged))
    hub.ingest(500, [forged])
    assert "conflicting" in hub.report("dev-x")["quarantined"][0]["reason"]


def test_gap_reported():
    readings, _ = trajectory(1, "stable", 300)
    _, deliveries = run_link("dev-x", readings, None)
    hub = Hub()
    for at, b in deliveries:
        hub.ingest(at, [r for r in b if r["seq"] not in (4, 5)])
    assert hub.report("dev-x", expected=len(readings))["gaps"] == [[4, 5]]


def test_edge_alert_precedes_hub_knowledge_during_outage():
    c = scenario.run()["casualties"]["ALPHA-1"]
    assert c["edge_alerts"][0]["ts"] < 1260 <= c["hub_alerts"][0]["known_at"]
    assert scenario.lag_minutes(c) > 5


def test_scenario_faults():
    a1 = scenario.run(fault="tamper")["casualties"]["ALPHA-1"]["sync"]
    assert a1["quarantined"] and not a1["verified"]
    assert scenario.run(fault="lose")["casualties"]["ALPHA-1"]["sync"]["gaps"] == [[66, 69]]
    assert scenario.run(fault="resend")["casualties"]["ALPHA-1"]["sync"]["duplicates_dropped"] == 1


def test_detector_rules():
    stable, _ = trajectory(9, "stable", 3600)
    spiked = [dict(r) for r in stable]
    spiked[100]["hr"], spiked[100]["sbp"] = 140, 100
    assert detect.alerts(spiked, "naive-si") and not detect.alerts(spiked, "persistent-si")


def test_eval_gate_and_stored_report_match():
    rep = evalrun.evaluate()
    d = rep["detectors"]
    assert d["persistent-si+trend"]["passes_gate"]
    assert not d["naive-si"]["passes_gate"] and d["naive-si"]["false_per_hour"] > d["persistent-si+trend"]["false_per_hour"]
    assert rep == evalrun.stored()


def test_audit_chain_detects_edit():
    log = audit.AuditLog()
    for i in range(3):
        log.append("medic", "read", f"x{i}")
    assert log.verify()["ok"]
    log.entries[1]["actor"] = "intruder"
    assert log.verify() == {"ok": False, "broken_at": 1, "entries": 3}


def test_role_scope_pseudonymises_and_limits_fields():
    rd = [{"ts": 0, "hr": 80, "sbp": 120, "spo2": 98, "rr": 16, "temp": 36.8}]
    assert "rr" not in audit.scope("evac", "ALPHA-1", rd)["readings"][0]
    rec = audit.scope("records", "ALPHA-1", rd)
    assert rec["subject"].startswith("P-") and "ALPHA" not in rec["subject"]


def test_fhir_bundle_valid_and_validator_catches_breakage():
    readings, _ = trajectory(1, "stable", 300)
    _, deliveries = run_link("dev-x", readings, None)
    recs = [r for _, b in deliveries for r in b]
    b = fhir.bundle("P-1", "dev-x", recs)
    assert fhir.validate(b) == []
    assert b["entry"][0]["resource"]["component"][0]["code"]["coding"][0]["code"] == "8867-4"
    b["entry"][0]["resource"]["status"] = "draft"
    assert fhir.validate(b)


def _facts():
    return handoff.facts("ALPHA-1", [{"ts": 1785, "hr": 150, "sbp": 80, "spo2": 93, "rr": 20, "temp": 36.8}],
                         [{"ts": 795, "rule": "shock index >= 0.9 for 3 readings"}],
                         {"gaps": [], "quarantined": [], "verified": True})


def test_handoff_validator_rejects_invented_numbers():
    f = _facts()
    assert handoff.invented_numbers(handoff.template(f), f) == []
    assert handoff.invented_numbers("S: heart rate 150, blood pressure 95/60", f) == ["95", "60"]


def test_handoff_offline_template_labelled(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = handoff.write(_facts())
    assert out["tier"] == "offline" and "offline" in out["source"]


def test_handoff_rejects_model_output_with_invented_number(monkeypatch):
    from relay import llm
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("S: HR 150. A: BP 95", "fallback", "small model"))
    out = handoff.write(_facts())
    assert out["rejected"] == ["95"] and out["source"].startswith("offline rules")


def test_handoff_accepts_clean_model_output(monkeypatch):
    from relay import llm
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("S: heart rate 150, systolic 80.", "fallback", "small model"))
    out = handoff.write(_facts())
    assert out["rejected"] == [] and out["source"] == "small model"


def test_handoff_labels_busy_and_visitor_limits(monkeypatch):
    from relay import llm

    def busy(*a, **k):
        raise llm.LimitReached("busy")

    monkeypatch.setattr(llm, "chat", busy)
    assert "busy" in handoff.write(_facts())["source"]

    def hourly(*a, **k):
        raise llm.LimitReached("hourly")

    monkeypatch.setattr(llm, "chat", hourly)
    assert "visitor limit" in handoff.write(_facts())["source"]


def test_llm_retries_busy_then_succeeds(monkeypatch):
    import io
    import json
    import urllib.error

    from relay import llm

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    calls = []

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake(req, timeout=0):
        calls.append(1)
        if len(calls) < 3:
            raise urllib.error.HTTPError("u", 429, "busy", {}, io.BytesIO(json.dumps({"error": {"limit": "busy", "retry_after": 1}}).encode()))
        return Resp(json.dumps({"choices": [{"message": {"content": "ok"}}], "x_tier": "fallback", "x_label": "small"}).encode())

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake)
    assert llm.chat("s", "p").text == "ok" and len(calls) == 3
