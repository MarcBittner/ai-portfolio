import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from buildops import analyse, engine, evaluate, plan, store, verify
from buildops import farm as farmmod
from buildops.api import app
from buildops.farm import generate

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh_state():
    store.PROPOSALS.clear()
    store.APPLIED.clear()
    store.AUDIT.clear()
    yield


def test_farm_is_seeded_and_sized():
    a, b = generate(7), generate(7)
    assert len(a.builders) == 24 and set(a.builders.values()) == set(farmmod.POOLS)
    assert [(x.id, x.wait, x.minutes, x.hit, x.error) for x in a.builds] == [
        (x.id, x.wait, x.minutes, x.hit, x.error) for x in b.builds]
    assert generate(8).key != a.key
    assert all(a.builds[int(x.id[1:])] is x for x in a.builds)


def test_metrics_are_exact_against_the_raw_builds():
    fm = generate(7)
    m = analyse.metrics(fm)
    assert m["builds"] == len(fm.builds) and m["failed_builds"] == sum(1 for x in fm.builds if x.error)
    assert m["failed_minutes"] == sum(x.minutes for x in fm.builds if x.error)
    assert m["cache_hit_pct"] == round(100 * sum(1 for x in fm.builds if x.hit and not x.error) / len(fm.builds), 1)
    waits = sorted(x.wait for x in fm.builds)
    assert m["p95_wait_min"] == waits[-(-95 * len(waits) // 100) - 1]
    assert m["within_wait_pct"] == round(100 * sum(w <= analyse.SLO_WAIT_MIN for w in waits) / len(waits), 1)
    assert m["rebuilt_minutes"] == sum(x.minutes - 1 for x in fm.builds if not x.error and not x.hit)


def test_findings_match_the_planted_problems():
    fm = generate(7)
    got = {(f["error"], f["attr"], f["value"]): f["builders"] for f in analyse.findings(fm)}
    assert got == {(k["error"], k["attr"], k["value"]): k["builders"] for k in fm.key}


def test_one_off_failures_are_not_findings():
    fm = generate(7)
    fs = analyse.findings(fm)
    assert analyse.transient(fm, fs) == 3
    assert analyse.findings(generate(5, problems=False)) == []


def test_package_problem_is_found_across_pools_and_the_flaky_builder_alone():
    fm = generate(7)
    fs = {f["error"]: f for f in analyse.findings(fm)}
    fod = fs["LNK2019_UNRESOLVED_EXTERNAL"]
    assert fod["attr"] == "package" and len({fm.builders[b] for b in fod["builders"]}) > 1
    assert fs["AGENT_DISCONNECT"]["attr"] == "builder" and len(fs["AGENT_DISCONNECT"]["builders"]) == 1
    assert plan.propose(fs["AGENT_DISCONNECT"], fm)["action"] == "drain_and_reimage"


def test_blast_radius_blocks_oversized_and_allows_in_limit():
    assert plan.blast(["a"] * 6, 24)["blocked"] is False
    b = plan.blast(["a"] * 7, 24)
    assert b["blocked"] and b["pct"] == 29.2
    fm = generate(7)
    props = {f["error"]: plan.propose(f, fm) for f in analyse.findings(fm)}
    assert props["QUEUE_SATURATION"]["blast"]["blocked"] and not props["LOW_CACHE_HIT"]["blast"]["blocked"]
    assert len(plan.canary(props["QUEUE_SATURATION"], 24)["scope"]) == plan.CANARY


def _pid(error: str, canary: bool = False) -> str:
    a = client.get("/api/analyze").json()
    f = next(x for x in a["findings"] if x["error"] == error)
    return (f["canary"] if canary else f["proposal"])["id"]


def test_apply_requires_approval_and_approval_changes_projection():
    pid = _pid("LOW_CACHE_HIT")
    assert client.post(f"/api/proposals/{pid}/apply").status_code == 409
    before = client.get("/api/analyze").json()
    assert client.post(f"/api/proposals/{pid}/decide", json={"approve": True}).status_code == 200
    r = client.post(f"/api/proposals/{pid}/apply")
    assert r.status_code == 200 and "Simulated" in r.json()["simulated"]
    after = client.get("/api/analyze").json()
    assert after["projected"]["rebuilt_minutes"] < before["metrics"]["rebuilt_minutes"]
    assert after["projected"]["cache_hit_pct"] > before["metrics"]["cache_hit_pct"]
    assert after["metrics"] == before["metrics"]
    assert [a["kind"] for a in client.get("/api/audit").json()][:2] == ["apply", "approve"]
    assert client.post(f"/api/proposals/{pid}/apply").status_code == 409


def test_oversized_proposal_cannot_be_approved_but_its_canary_can():
    pid = _pid("QUEUE_SATURATION")
    r = client.post(f"/api/proposals/{pid}/decide", json={"approve": True})
    assert r.status_code == 409 and "blast radius" in r.json()["detail"]
    assert client.post(f"/api/proposals/{pid}/apply").status_code == 409
    base = client.get("/api/analyze").json()["metrics"]["p95_wait_min"]
    cid = _pid("QUEUE_SATURATION", canary=True)
    assert client.post(f"/api/proposals/{cid}/decide", json={"approve": True}).status_code == 200
    assert client.post(f"/api/proposals/{cid}/apply").status_code == 200
    a = client.get("/api/analyze").json()
    assert a["projected"]["within_wait_pct"] > a["metrics"]["within_wait_pct"] and base == a["metrics"]["p95_wait_min"]


def test_canary_projection_is_smaller_than_the_full_change():
    fm = generate(7)
    f = next(x for x in analyse.findings(fm) if x["error"] == "QUEUE_SATURATION")
    full = analyse.metrics(fm, [(f, f["builders"])])["within_wait_pct"]
    part = analyse.metrics(fm, [(f, f["builders"][:4])])["within_wait_pct"]
    assert analyse.metrics(fm)["within_wait_pct"] < part < full


def test_handover_reflects_state():
    first = client.get("/api/handover").json()["text"]
    assert "Waiting for a decision" in first and "Applied in simulation" not in first
    pid = _pid("AGENT_DISCONNECT")
    client.post(f"/api/proposals/{pid}/decide", json={"approve": True})
    client.post(f"/api/proposals/{pid}/apply")
    again = client.get("/api/handover").json()["text"]
    assert "Applied in simulation" in again and "Projected after the applied changes" in again
    assert "Nothing here was changed on a real system." in again


def test_unknown_ids_404():
    assert client.post("/api/proposals/nope/decide", json={"approve": True}).status_code == 404
    assert client.post("/api/findings/nope/explain", json={}).status_code == 404


def test_verifier_catches_drift_and_unknown_ids():
    facts = ("DISK_FULL_WORKSPACE on pool linux-x64. 66 of 78 builds failed on 6 builder(s), "
             "700 builder-minutes lost.")
    assert verify.check("66 of 78 builds failed on linux-x64.", facts)["passed"]
    assert verify.check("60 of 78 builds failed.", facts)["numbers_bad"] == ["60"]
    assert sorted(verify.check("builds on win-x64 and wx-03.", facts)["ids_bad"]) == ["win-x64", "wx-03"]


def test_model_text_that_drops_the_cause_is_rejected(monkeypatch):
    f = _cache_finding()
    srv = _gateway(monkeypatch, f"{f['builds']} builds on {f['value']} hit an unrelated DNS issue.")
    r = client.post(f"/api/findings/{f['id']}/explain", json={"use_model": True}).json()
    srv.shutdown()
    assert r["answer_source"] == "template" and r["verification"]["cause_kept"] is False


def test_simulated_bad_model_answer_is_rejected_for_the_template():
    fid = client.get("/api/analyze").json()["findings"][0]["id"]
    r = client.post(f"/api/findings/{fid}/explain", json={"simulate_bad": True}).json()
    assert r["answer_source"] == "template" and r["verification"]["passed"] is False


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


def _cache_finding():
    return next(f for f in client.get("/api/analyze").json()["findings"] if f["error"] == "LOW_CACHE_HIT")


def test_model_text_is_used_when_it_verifies(monkeypatch):
    f = _cache_finding()
    srv = _gateway(monkeypatch, f"{f['builds']} builds on {f['value']} rebuilt what the cache should serve: "
                                f"the cache upload is not running.")
    r = client.post(f"/api/findings/{f['id']}/explain", json={"use_model": True}).json()
    srv.shutdown()
    assert r["answer_source"] == "model" and r["tier"] == "free"


def test_drifting_or_offline_model_text_falls_back(monkeypatch):
    f = _cache_finding()
    srv = _gateway(monkeypatch, f"Probably 99 builds on {f['value']} missed the cache.")
    r = client.post(f"/api/findings/{f['id']}/explain", json={"use_model": True}).json()
    assert r["answer_source"] == "template" and r["verification"]["numbers_bad"] == ["99"]
    srv.shutdown()
    srv = _gateway(monkeypatch, f"{f['builds']} builds need the cache upload.", tier="offline")
    r = client.post(f"/api/findings/{f['id']}/explain", json={"use_model": True}).json()
    srv.shutdown()
    assert r["answer_source"] == "template" and r["tier"] == "offline"


def test_unreachable_gateway_degrades_with_a_label(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    f = _cache_finding()
    r = client.post(f"/api/findings/{f['id']}/explain", json={"use_model": True}).json()
    assert r["tier"] == "error" and r["answer_source"] == "template"


def test_eval_reproduces_and_passes_the_gate():
    a, b = evaluate.run(), evaluate.run()
    assert a["digest"] == b["digest"] and a["gate_passed"]
    assert a["held_out"]["recall"] >= 0.95 and a["no_problem_farms_findings"] == 0


def test_health_and_page():
    assert client.get("/health").json()["status"] == "ok"
    assert "Build farm operations assistant" in client.get("/").text
    assert engine.farm().seed == 7


def test_truncated_model_reply_keeps_whole_sentences():
    assert engine._whole_sentences("One done. Two cut of") == "One done."
    assert engine._whole_sentences("Only one fragment") == "Only one fragment"


def test_findings_carry_a_game_build_failure_class():
    classes = {f["error"]: f["failure_class"] for f in engine.analyze()["findings"]}
    assert classes["LNK2019_UNRESOLVED_EXTERNAL"] == "link"
    assert classes["LOW_CACHE_HIT"] == "shader/cook"
    assert classes["DISK_FULL_WORKSPACE"] == "disk/agent"
