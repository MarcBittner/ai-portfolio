import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from rollout import analyse, engine, evaluate, evidence, remediate, store, verify, waves
from rollout.api import app
from rollout.fleet import FIXED_VERSION, generate

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh_state():
    store._sessions.clear()
    store.COUNTERS.update({k: 0 for k in store.COUNTERS})
    yield


def _rolled(seed: int = 7):
    fl = generate(seed)
    plan = waves.build(fl, "staged")
    results = [waves.run_wave(fl, w) for w in plan["waves"]]
    return fl, plan, results


def _api_rollout():
    client.post("/api/plan", json={"strategy": "staged"})
    assert client.post("/api/plan/decide", json={"approve": True}).status_code == 200
    for i in range(5):
        assert client.post(f"/api/waves/{i}/run", json={}).status_code == 200


def test_fleet_is_seeded_and_sized():
    a, b = generate(7), generate(7)
    assert len(a.hosts) == 60 and len(a.in_scope) == 56
    assert [(h.id, h.version_before, h.status, h.fips, h.age_h) for h in a.hosts] == [
        (h.id, h.version_before, h.status, h.fips, h.age_h) for h in b.hosts]
    assert generate(8).key != a.key
    assert {k["cause"] for k in a.key} == {"UNREACHABLE_ACCOUNT", "RESTART_PENDING", "FIPS_DRIFT",
                                           "STALE_EVIDENCE", "STALE_TEMPLATE"}


def test_staged_plan_covers_every_in_scope_host_once_within_the_limits():
    fl = generate(7)
    p = waves.build(fl, "staged")
    ids = [h for w in p["waves"] for h in w["hosts"]]
    assert sorted(ids) == sorted(h.id for h in fl.in_scope) and len(set(ids)) == len(ids)
    assert not p["blocked"] and all(w["pct"] <= waves.WAVE_LIMIT_PCT for w in p["waves"])
    assert p["waves"][0]["name"] == "canary" and p["waves"][0]["count"] >= waves.CANARY_MIN


def test_no_tenant_loses_more_than_half_its_appliances_in_one_wave():
    fl = generate(7)
    by = fl.by_id()
    for w in waves.build(fl, "staged")["waves"]:
        for t in {by[h].tenant for h in w["hosts"] if by[h].tenant}:
            in_wave = sum(1 for h in w["hosts"] if by[h].tenant == t)
            assert in_wave / 6 <= waves.TENANT_WAVE_LIMIT_PCT / 100


def test_jitter_is_deterministic_and_inside_the_window():
    a, b = waves.build(generate(7), "staged"), waves.build(generate(7), "staged")
    assert a["waves"][2]["schedule"] == b["waves"][2]["schedule"]
    for w in a["waves"]:
        for t in w["schedule"].values():
            assert 0 <= int(t.split(":")[1][:2]) < waves.JITTER_MIN
    assert len({t for w in a["waves"] for t in w["schedule"].values()}) > 20


def test_all_at_once_is_blocked_by_wave_and_tenant_limits():
    p = waves.build(generate(7), "single")
    assert p["blocked"] and "limit 35.0%" in p["reason"] and "tenant" in p["reason"]


def test_a_bad_patch_halts_the_rollout():
    fl = generate(7)
    p = waves.build(fl, "staged")
    res = waves.run_wave(fl, p["waves"][0], bad_patch=True)
    assert res["halt"] and res["failed"] == p["waves"][0]["count"]


def test_default_rollout_does_not_halt_and_reports_more_than_it_delivers():
    fl, _, results = _rolled()
    assert not any(r["halt"] for r in results)
    m = analyse.metrics(fl)
    assert m["reported"] == sum(analyse.reported_ok(h) for h in fl.in_scope)
    assert m["verified"] == sum(1 for h in fl.in_scope if h.running == FIXED_VERSION and h.fips and h.age_h <= 72)
    assert m["reported_pct"] > m["verified_pct"] and m["gap"] == m["reported"] - m["verified"]


def test_findings_match_the_planted_problems_and_transients_are_left_out():
    fl, _, _ = _rolled()
    got = {(f["cause"], f["attr"], f["value"]): f["hosts"] for f in analyse.findings(fl)}
    assert got == {(k["cause"], k["attr"], k["value"]): k["hosts"] for k in fl.key}
    assert analyse.transient(fl) == 2 and analyse.isolated(fl) == 0
    clean = generate(5, problems=False)
    for w in waves.build(clean, "staged")["waves"]:
        waves.run_wave(clean, w)
    assert analyse.findings(clean) == [] and analyse.metrics(clean)["gap"] == 0


def test_one_unreachable_host_is_not_a_group_finding():
    fl, _, _ = _rolled()
    only = next(h for h in fl.in_scope if h.status == "installed" and h.account != "gov-tenants-b")
    only.status, only.running = "timeout", only.version_before
    assert all(f["cause"] != "UNREACHABLE_ACCOUNT" or f["value"] == "gov-tenants-b" for f in analyse.findings(fl))
    assert analyse.isolated(fl) >= 1


def test_verification_needs_the_rollout_to_finish():
    assert client.get("/api/verify").status_code == 409
    client.post("/api/plan", json={"strategy": "staged"})
    assert client.post("/api/waves/0/run", json={}).status_code == 409
    assert client.post("/api/plan/decide", json={"approve": True}).status_code == 200
    assert client.post("/api/waves/1/run", json={}).status_code == 409
    assert client.post("/api/waves/0/run", json={}).status_code == 200
    assert client.post("/api/waves/0/run", json={}).status_code == 409


def test_blocked_plan_cannot_be_approved():
    assert client.post("/api/plan", json={"strategy": "single"}).json()["blocked"]
    r = client.post("/api/plan/decide", json={"approve": True})
    assert r.status_code == 409 and "blast radius" in r.json()["detail"]
    assert client.post("/api/plan", json={"strategy": "nope"}).status_code == 422


def test_halted_rollout_refuses_further_waves():
    client.post("/api/plan", json={"strategy": "staged"})
    client.post("/api/plan/decide", json={"approve": True})
    assert client.post("/api/waves/0/run", json={"bad_patch": True}).json()["wave"]["status"] == "halted"
    assert client.post("/api/waves/1/run", json={}).status_code == 409
    client.post("/api/reset")
    assert client.get("/api/plan").json()["plan"] is None


def test_fixes_need_approval_and_raise_the_verified_share():
    _api_rollout()
    before = client.get("/api/verify").json()
    nonblocked = [f for f in before["findings"] if not f["proposal"]["blast"]["blocked"]]
    pid = nonblocked[0]["proposal"]["id"]
    assert client.post(f"/api/proposals/{pid}/apply").status_code == 409
    assert client.post(f"/api/proposals/{pid}/decide", json={"approve": True}).status_code == 200
    assert client.post(f"/api/proposals/{pid}/apply").json()["status"] == "applied"
    after = client.get("/api/verify").json()
    assert after["metrics"]["verified"] > before["metrics"]["verified"]
    assert len(after["findings"]) == len(before["findings"]) - 1
    assert client.post(f"/api/proposals/{pid}/decide", json={"approve": True}).status_code == 409


def test_oversized_template_change_is_blocked_until_narrowed_to_a_canary():
    _api_rollout()
    f = next(x for x in client.get("/api/verify").json()["findings"] if x["cause"] == "STALE_TEMPLATE")
    assert f["proposal"]["blast"]["blocked"] and f["canary"]["blast"]["hosts"] == remediate.CANARY
    r = client.post(f"/api/proposals/{f['proposal']['id']}/decide", json={"approve": True})
    assert r.status_code == 409 and store.COUNTERS["blocked"] == 1
    cid = f["canary"]["id"]
    client.post(f"/api/proposals/{cid}/decide", json={"approve": True})
    client.post(f"/api/proposals/{cid}/apply")
    still = [x for x in client.get("/api/verify").json()["findings"] if x["cause"] == "STALE_TEMPLATE"]
    assert still and engine.fleet().stale_templates


def test_applying_every_fix_clears_all_findings_and_evidence_passes():
    _api_rollout()
    for f in client.get("/api/verify").json()["findings"]:
        pid = f["proposal"]["id"]
        if f["proposal"]["blast"]["blocked"]:
            pid = f["canary"]["id"]
            client.post(f"/api/proposals/{pid}/decide", json={"approve": True})
            client.post(f"/api/proposals/{pid}/apply")
            continue
        client.post(f"/api/proposals/{pid}/decide", json={"approve": True})
        client.post(f"/api/proposals/{pid}/apply")
    assert [f["cause"] for f in client.get("/api/verify").json()["findings"]] == ["STALE_TEMPLATE"]
    fl = engine.fleet()
    fl.stale_templates.clear()
    m = analyse.metrics(fl)
    assert m["verified"] == m["in_scope"] and m["gap"] == 0
    rec = evidence.record(fl)
    assert rec["summary"]["passing"] == 4 and rec["poam_items"] == []


def test_evidence_indicators_and_poam_follow_the_state():
    fl, _, _ = _rolled()
    rec = evidence.record(fl)
    ids = {i["id"]: i for i in rec["indicators"]}
    assert ids["KSI-PATCH"]["status"] == "fail" and ids["KSI-PATCH"]["total"] == 56
    assert ids["KSI-IMAGE"]["measured"] == ids["KSI-IMAGE"]["total"] - 1
    assert ids["KSI-PATCH"]["reverify_by"] == "2026-12-11"
    assert len(rec["poam_items"]) == len(analyse.findings(fl)) == rec["summary"]["open_poam"]
    assert {p["scheduled_completion"] for p in rec["poam_items"]} <= {"2026-12-23", "2027-01-07"}
    assert json.loads(json.dumps(rec)) == rec


def test_verifier_rejects_unknown_numbers_ids_and_a_lost_cause():
    facts = "RESTART_PENDING on group auth. 4 of 6 hosts affected (sv-10, sv-11)."
    assert verify.check("4 hosts, sv-10 needs a restart", facts, "restart")["passed"]
    assert verify.check("5 hosts need a restart", facts, "restart")["numbers_bad"] == ["5"]
    assert verify.check("sv-99 needs a restart", facts, "restart")["ids_bad"] == ["sv-99"]
    assert not verify.check("4 hosts are fine", facts, "restart")["cause_kept"]


def test_simulated_bad_model_answer_is_rejected_for_the_template():
    _api_rollout()
    fid = client.get("/api/verify").json()["findings"][0]["id"]
    r = client.post(f"/api/findings/{fid}/explain", json={"simulate_bad": True}).json()
    assert r["answer_source"] == "template" and r["verification"]["passed"] is False
    m = client.post("/api/evidence/monthly", json={"simulate_bad": True}).json()
    assert m["answer_source"] == "template" and m["verification"]["passed"] is False


class _Gateway(BaseHTTPRequestHandler):
    reply = ""
    tier = "free"

    def do_POST(self):
        self.rfile.read(int(self.headers["content-length"]))
        body = json.dumps({"choices": [{"message": {"content": self.reply}}], "model": "stub",
                           "x_tier": self.tier, "x_label": ""}).encode()
        self.send_response(200)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def _gateway(monkeypatch, reply: str, tier: str = "free"):
    h = type("H", (_Gateway,), {"reply": reply, "tier": tier})
    srv = HTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    return srv


def _finding(cause: str):
    _api_rollout()
    return next(f for f in client.get("/api/verify").json()["findings"] if f["cause"] == cause)


def test_model_text_is_used_when_it_verifies(monkeypatch):
    f = _finding("RESTART_PENDING")
    srv = _gateway(monkeypatch, f"{f['count']} hosts such as {f['hosts'][0]} still run the old library; "
                                "restart the service.")
    r = client.post(f"/api/findings/{f['id']}/explain", json={"use_model": True}).json()
    srv.shutdown()
    assert r["answer_source"] == "model" and r["tier"] == "free"


def test_drifting_or_offline_model_text_falls_back(monkeypatch):
    f = _finding("FIPS_DRIFT")
    srv = _gateway(monkeypatch, "Probably 99 hosts have FIPS off.")
    r = client.post(f"/api/findings/{f['id']}/explain", json={"use_model": True}).json()
    assert r["answer_source"] == "template" and r["verification"]["numbers_bad"] == ["99"]
    srv.shutdown()
    srv = _gateway(monkeypatch, f"{f['count']} hosts have FIPS crypto off.", tier="offline")
    r = client.post(f"/api/findings/{f['id']}/explain", json={"use_model": True}).json()
    srv.shutdown()
    assert r["answer_source"] == "template" and r["tier"] == "offline"


def test_monthly_summary_uses_a_verified_model_text(monkeypatch):
    _api_rollout()
    facts = evidence.monthly_facts(engine.fleet())
    nums = facts.split("Month 2026-12. ")[1]
    srv = _gateway(monkeypatch, "Verified patch coverage is 41 of 56 hosts (73.2%); 5 POA&M items remain open.")
    r = client.post("/api/evidence/monthly", json={"use_model": True}).json()
    srv.shutdown()
    assert "41 of 56" in nums and r["answer_source"] == "model"


def test_unreachable_gateway_degrades_with_a_label(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    f = _finding("FIPS_DRIFT")
    r = client.post(f"/api/findings/{f['id']}/explain", json={"use_model": True}).json()
    assert r["tier"] == "error" and r["answer_source"] == "template"


def test_eval_reproduces_and_passes_the_gate():
    a, b = evaluate.run(), evaluate.run()
    assert a["digest"] == b["digest"] and a["gate_passed"]
    assert a["held_out"]["recall"] >= 0.95 and a["held_out"]["baseline_recall"] < 0.5


def test_sessions_are_isolated():
    a, b = {"x-session": "a"}, {"x-session": "b"}
    client.post("/api/plan", json={"strategy": "staged"}, headers=a)
    assert client.get("/api/plan", headers=a).json()["plan"]["strategy"] == "staged"
    assert client.get("/api/plan", headers=b).json()["plan"] is None
    assert [x["kind"] for x in client.get("/api/audit", headers=a).json()] == ["plan"]
    assert client.get("/api/audit", headers=b).json() == []


def test_health_and_page():
    assert client.get("/health").json()["status"] == "ok"
    assert "Fleet patch rollout verifier" in client.get("/").text
    assert engine.fleet().seed == 7


def test_monthly_prompt_defines_the_acronym():
    from rollout import model
    assert "plan of action and milestones" in model.build_prompt("x", "monthly")


def test_truncated_model_reply_keeps_whole_sentences():
    assert engine._whole_sentences("One done. Two cut of") == "One done."
    assert engine._whole_sentences("Only one fragment") == "Only one fragment"
