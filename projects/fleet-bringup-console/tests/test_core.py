import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from fleetops import analyse, engine, evaluate, plan, store, verify
from fleetops.api import app
from fleetops.fleet import generate

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh_state():
    store.PROPOSALS.clear()
    store.APPLIED.clear()
    store.AUDIT.clear()
    yield


def test_fleet_is_seeded_and_sized():
    a, b = generate(7), generate(7)
    assert len(a.servers) == 48 and {s.rack for s in a.servers} == {f"r0{i}" for i in range(1, 7)}
    assert [s.attempts for s in a.servers] == [s.attempts for s in b.servers]
    assert generate(8).key != a.key


def test_metrics_are_exact_against_the_raw_attempts():
    fl = generate(7)
    m = analyse.metrics(fl)
    assert m["first_attempt_ok"] == sum(1 for s in fl.servers if not s.attempts[0]["error"])
    assert m["ready"] + m["stuck"] == 48
    lost = sum(sum(a["minutes"].values()) for s in fl.servers for a in s.attempts if a["error"])
    assert m["wasted_minutes"] == lost
    times = sorted(analyse.ttr(s) for s in fl.servers if s.state == "ready")
    assert m["ttr_within_slo"] == sum(t <= analyse.SLO_TTR_MIN for t in times)
    assert m["ttr_p95_min"] == times[-(-95 * len(times) // 100) - 1]
    assert [f["failed_attempts"] for f in m["funnel"]] == [
        sum(1 for s in fl.servers for a in s.attempts if a["stage"] == st) for st in
        ["discover", "bmc_validate", "pxe", "image", "burnin"]]


def test_findings_match_the_planted_problems():
    fl = generate(7)
    got = {(f["error"], f["attr"], f["value"]): f["servers"] for f in analyse.findings(fl)}
    assert got == {(k["error"], k["attr"], k["value"]): k["servers"] for k in fl.key}


def test_one_off_failures_are_not_findings():
    fl = generate(7)
    fs = analyse.findings(fl)
    assert analyse.transient(fl, fs) >= 1
    assert all(len(f["servers"]) >= 1 and f["attempts"] >= 3 for f in fs)
    assert analyse.findings(generate(5, problems=False)) == []


def test_cross_rack_cause_is_found_by_image_not_rack():
    f = next(x for x in analyse.findings(generate(7)) if x["error"] == "IMAGE_CHECKSUM_MISMATCH")
    assert f["attr"] == "image" and len({s.split("-")[0] for s in f["servers"]}) == 3


def test_ecc_node_is_a_server_finding_with_the_hardware_fix():
    fl = generate(7)
    f = next(x for x in analyse.findings(fl) if x["error"] == "ECC_UNCORRECTABLE")
    assert f["attr"] == "server" and plan.propose(f, fl)["action"] == "quarantine_and_rma"


def test_blast_radius_blocks_oversized_and_allows_in_limit():
    assert plan.blast(["a"] * 12, 48)["blocked"] is False
    b = plan.blast(["a"] * 13, 48)
    assert b["blocked"] and b["pct"] == 27.1
    fl = generate(7)
    props = {f["error"]: plan.propose(f, fl) for f in analyse.findings(fl)}
    assert props["SLOW_BURNIN"]["blast"]["blocked"] and not props["DHCP_TIMEOUT"]["blast"]["blocked"]
    assert len(plan.canary(props["SLOW_BURNIN"], 48)["scope"]) == plan.CANARY


def _pid(error: str, canary: bool = False) -> str:
    a = client.get("/api/analyze").json()
    f = next(x for x in a["findings"] if x["error"] == error)
    return (f["canary"] if canary else f["proposal"])["id"]


def test_apply_requires_approval_and_approval_changes_projection():
    pid = _pid("DHCP_TIMEOUT")
    assert client.post(f"/api/proposals/{pid}/apply").status_code == 409
    before = client.get("/api/analyze").json()
    assert client.post(f"/api/proposals/{pid}/decide", json={"approve": True}).status_code == 200
    r = client.post(f"/api/proposals/{pid}/apply")
    assert r.status_code == 200 and "Simulated" in r.json()["simulated"]
    after = client.get("/api/analyze").json()
    assert after["projected"]["stuck"] == before["metrics"]["stuck"] - 8
    assert after["metrics"] == before["metrics"]
    assert [a["kind"] for a in client.get("/api/audit").json()][:2] == ["apply", "approve"]
    assert client.post(f"/api/proposals/{pid}/apply").status_code == 409


def test_oversized_proposal_cannot_be_approved_but_its_canary_can():
    pid = _pid("SLOW_BURNIN")
    r = client.post(f"/api/proposals/{pid}/decide", json={"approve": True})
    assert r.status_code == 409 and "blast radius" in r.json()["detail"]
    assert client.post(f"/api/proposals/{pid}/apply").status_code == 409
    cid = _pid("SLOW_BURNIN", canary=True)
    assert client.post(f"/api/proposals/{cid}/decide", json={"approve": True}).status_code == 200
    assert client.post(f"/api/proposals/{cid}/apply").status_code == 200
    assert client.get("/api/analyze").json()["projected"]["ready"] >= client.get(
        "/api/analyze").json()["metrics"]["ready"]


def test_unknown_ids_404():
    assert client.post("/api/proposals/nope/decide", json={"approve": True}).status_code == 404
    assert client.post("/api/findings/nope/explain", json={}).status_code == 404


def test_verifier_catches_drift_and_unknown_ids():
    facts = "DHCP_TIMEOUT at stage pxe. 8 of 8 servers with rack=r04 are affected, 24 attempts."
    assert verify.check("8 of 8 servers on r04 failed 24 attempts.", facts)["passed"]
    assert verify.check("7 of 8 servers on r04.", facts)["numbers_bad"] == ["7"]
    assert verify.check("servers on r09.", facts)["ids_bad"] == ["r09"]


def test_model_text_that_drops_the_cause_is_rejected(monkeypatch):
    f = _dhcp_finding()
    srv = _gateway(monkeypatch, f"All {len(f['servers'])} servers on {f['value']} have a DNS issue.")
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


def _dhcp_finding():
    return next(f for f in client.get("/api/analyze").json()["findings"] if f["error"] == "DHCP_TIMEOUT")


def test_model_text_is_used_when_it_verifies(monkeypatch):
    f = _dhcp_finding()
    n, rack = len(f["servers"]), f["value"]
    srv = _gateway(monkeypatch, f"All {n} servers on {rack} cannot reach PXE: the VLAN is missing.")
    r = client.post(f"/api/findings/{f['id']}/explain", json={"use_model": True}).json()
    srv.shutdown()
    assert r["answer_source"] == "model" and r["tier"] == "free"


def test_drifting_or_offline_model_text_falls_back(monkeypatch):
    f = _dhcp_finding()
    srv = _gateway(monkeypatch, "Probably 99 servers on r01.")
    r = client.post(f"/api/findings/{f['id']}/explain", json={"use_model": True}).json()
    assert r["answer_source"] == "template" and r["verification"]["numbers_bad"] == ["99"]
    srv.shutdown()
    srv = _gateway(monkeypatch, f"{len(f['servers'])} servers need the VLAN.", tier="offline")
    r = client.post(f"/api/findings/{f['id']}/explain", json={"use_model": True}).json()
    srv.shutdown()
    assert r["answer_source"] == "template" and r["tier"] == "offline"


def test_unreachable_gateway_degrades_with_a_label(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    f = _dhcp_finding()
    r = client.post(f"/api/findings/{f['id']}/explain", json={"use_model": True}).json()
    assert r["tier"] == "error" and r["answer_source"] == "template"


def test_eval_reproduces_and_passes_the_gate():
    a, b = evaluate.run(), evaluate.run()
    assert a["digest"] == b["digest"] and a["gate_passed"]
    assert a["held_out"]["recall"] >= 0.95 and a["no_problem_fleets_findings"] == 0


def test_health_and_page():
    assert client.get("/health").json()["status"] == "ok"
    assert "Fleet bring-up console" in client.get("/").text
    assert engine.fleet().seed == 7


def test_truncated_model_reply_keeps_whole_sentences():
    assert engine._whole_sentences("One done. Two cut of") == "One done."
    assert engine._whole_sentences("Only one fragment") == "Only one fragment"
