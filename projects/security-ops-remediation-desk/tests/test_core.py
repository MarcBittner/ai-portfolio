import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from secopsrem import actions, evaluate, fleet, policy, store, triage
from secopsrem.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    store.reset()


def by_kind(seed=7):
    return {k: c for c in triage.cases(fleet.get(seed)) for k in c["kinds"]}


def test_fleet_is_seeded_and_has_answer_key():
    a, b = fleet.build(3), fleet.build(3)
    assert [x["id"] for x in a.alerts] == [x["id"] for x in b.alerts]
    assert {x["truth"]["label"] for x in a.alerts} == {"attack", "benign"}
    assert {d["ring"] for d in a.devices.values()} == {"canary", "early", "broad"}


def test_triage_never_reads_the_answer_key():
    fl = fleet.get(7)
    for a in fl.alerts:
        masked = {**a, "truth": {"kind": "x", "label": "x"}}
        assert triage.score_alert(a, fl)["score"] == triage.score_alert(masked, fl)["score"]


@pytest.mark.parametrize("kind,verdict", [("infostealer_cookie_theft", "contain"), ("mfa_fatigue_remote_tool", "contain"),
                                          ("credential_dump", "investigate"), ("unsigned_persistence", "investigate"),
                                          ("mcp_server_exfil", "investigate"), ("mdm_remediation_script", "close"),
                                          ("it_remote_support", "close"), ("ai_assistant_git", "close"), ("password_manager_extension", "close")])
def test_scenario_verdicts(kind, verdict):
    assert by_kind()[kind]["verdict"] == verdict


def test_known_miss_is_left_as_needs_info_not_closed():
    assert by_kind()["signed_lolbin_dump"]["verdict"] == "needs_info"


def test_change_ticket_must_cover_device_and_time():
    fl = fleet.get(7)
    a = next(x for x in fl.alerts if x["truth"]["kind"] == "mdm_remediation_script")
    assert any(s["signal"] == "change_ticket" for s in triage.signals(a, fl))
    other = {**a, "ts": a["ts"] + 500}
    assert not any(s["signal"] == "change_ticket" for s in triage.signals(other, fl))


def test_alerts_group_into_cases_by_owner_and_time():
    c = by_kind()["mfa_fatigue_remote_tool"]
    assert len(c["alerts"]) == 2


def test_note_verifier_rejects_invented_numbers():
    c = triage.cases(fleet.get(7))[0]
    assert triage.verify(triage.template(c), c)["passed"]
    assert not triage.verify("47 hosts are compromised", c)["passed"]


def test_policy_validation_and_guards():
    fl = fleet.get(7)
    ok = policy.SAMPLES[0]["policy"]
    assert policy.guards(ok, fl) == []
    assert policy.validate({**ok, "rings": ["broad"]})
    assert policy.validate({**ok, "rings": ["early", "canary"]})
    assert policy.validate({**ok, "block_unsigned": ["usb"]})
    assert policy.validate({**ok, "extra": 1})
    assert policy.validate({**ok, "block_unsigned": [], "require": []})
    assert policy.validate("x")
    assert "audit mode first" in policy.guards(policy.SAMPLES[4]["policy"], fl)[0]
    assert policy.guards({**policy.SAMPLES[4]["policy"], "mode": "audit"}, fl) == []


def test_rollout_halts_and_rolls_back_when_a_ring_breaks_too_much():
    r = policy.rollout(policy.SAMPLES[1]["policy"], fleet.get(7))
    assert r["status"] == "rolled_back" and r["halted_at"] == "early"
    assert all(s["rolled_back"] for s in r["steps"]) and r["steps"][0]["gate"] == "pass"
    assert [s["ring"] for s in r["steps"]] == ["canary", "early"]


def test_rollout_completes_when_safe_and_audit_never_breaks():
    fl = fleet.get(7)
    assert policy.rollout(policy.SAMPLES[0]["policy"], fl)["status"] == "completed"
    assert policy.rollout(policy.SAMPLES[2]["policy"], fl)["status"] == "completed"
    assert policy.rollout({**policy.SAMPLES[1]["policy"], "mode": "audit"}, fl)["status"] == "audited"


def test_containment_refused_on_benign_verdict_and_needs_approval():
    cs = {c["id"]: c for c in triage.cases(fleet.get(7))}
    close = next(c for c in cs.values() if c["verdict"] == "close")
    assert actions.propose(close, False)[0] is None
    top = next(c for c in cs.values() if c["verdict"] == "contain")
    p, _ = actions.propose(top, False)
    assert actions.apply(p["id"])[0] is None
    assert actions.decide(p["id"], True)[0]["status"] == "approved"
    assert actions.apply(p["id"])[0]["status"] == "applied" and top["device"] in store.ISOLATED


def test_isolation_needs_contain_verdict_and_budget_holds(monkeypatch):
    inv = next(c for c in triage.cases(fleet.get(7)) if c["verdict"] == "investigate")
    assert actions.propose(inv, True)[0] is None
    monkeypatch.setattr(store, "ISOLATION_BUDGET", 0)
    top = next(c for c in triage.cases(fleet.get(7)) if c["verdict"] == "contain")
    p, err = actions.propose(top, False)
    assert p is None and "already isolated" in err


def test_eval_gate_is_reproducible_and_beats_the_baseline():
    a, b = evaluate.run(), evaluate.run()
    assert a["digest"] == b["digest"] and a["gate_passed"]
    assert a["triage"]["false_escalations"] == 0 < a["baseline"]["false_escalations"]


def test_api_walkthrough():
    cs = client.get("/api/cases").json()
    assert cs[0]["verdict"] == "contain" and "kinds" not in cs[0]
    r = client.post(f"/api/cases/{cs[0]['id']}/explain", json={"use_model": False}).json()
    assert r["note_source"] == "template" and r["playbook"]
    p = client.post(f"/api/cases/{cs[0]['id']}/propose", json={}).json()
    assert client.post(f"/api/proposals/{p['id']}/apply").status_code == 409
    client.post(f"/api/proposals/{p['id']}/decide", json={"approve": True})
    assert client.post(f"/api/proposals/{p['id']}/apply").json()["status"] == "applied"
    close = next(c for c in cs if c["verdict"] == "close")
    assert client.post(f"/api/cases/{close['id']}/propose", json={}).status_code == 409
    assert client.get("/api/cases/NOPE/truth").status_code == 404
    assert client.get("/health").json()["status"] == "ok"
    assert "Endpoint alert triage desk" in client.get("/").text


def test_policy_api_refuses_then_rolls_back():
    s = {x["id"]: x["policy"] for x in policy.SAMPLES}
    assert client.post("/api/policy/rollout", json={"policy": s["nocanary"]}).json()["violations"]
    r = client.post("/api/policy/rollout", json={"policy": s["downloads"]}).json()
    assert r["status"] == "rolled_back"
    assert client.post("/api/policy/check", json={"policy": s["wide"]}).json()["violations"]


class _Gw(BaseHTTPRequestHandler):
    reply = ""
    tier = "free"

    def do_POST(self):
        self.rfile.read(int(self.headers["content-length"]))
        body = json.dumps({"choices": [{"message": {"content": type(self).reply}}], "model": "stub", "x_tier": type(self).tier}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def gateway(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), _Gw)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    yield _Gw
    srv.shutdown()


def test_model_note_used_only_when_numbers_check_out(gateway):
    c = triage.cases(fleet.get(7))[0]
    gateway.reply = f"Score {c['score']} on {c['device']}: isolate it."
    r = triage.explain(c, True, False, "v")
    assert r["note_source"] == "model" and r["verification"]["passed"]
    gateway.reply = "612 hosts are affected."
    r = triage.explain(c, True, False, "v")
    assert r["note_source"] == "template" and r["verification"]["numbers_bad"] == ["612"]
    gateway.tier = "offline"
    gateway.reply = "ok"
    assert triage.explain(c, True, False, "v")["note_source"] == "template"
    gateway.tier = "free"


def test_model_policy_accepted_only_if_valid(gateway):
    fl = fleet.get(7)
    gateway.reply = json.dumps(policy.SAMPLES[0]["policy"])
    assert policy.draft("x", True, "v", fl)["source"] == "model"
    gateway.reply = json.dumps({**policy.SAMPLES[0]["policy"], "rings": ["broad"]})
    r = policy.draft("block unsigned startup", True, "v", fl)
    assert r["source"] == "template" and r["rejected"]
    gateway.reply = "not json"
    assert policy.draft("x", True, "v", fl)["rejected"]


def test_unreachable_gateway_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    c = triage.cases(fleet.get(7))[0]
    assert triage.explain(c, True, False, "v")["tier"] == "error"


def test_remediation_needs_every_fix_and_a_lesson():
    c = by_kind()["infostealer_cookie_theft"]
    r = client.post(f"/api/cases/{c['id']}/ticket")
    assert r.status_code == 200
    t = r.json()
    assert len(t["steps"]) == 3 and {s["team"] for s in t["steps"]} >= {"Endpoint engineering", "Identity (Okta, AD)", "Business owner"}
    assert client.post(f"/api/cases/{c['id']}/ticket").json()["id"] == t["id"]
    assert "3 fix(es) still open" in client.post(f"/api/tickets/{t['id']}/close").json()["detail"]
    for n in range(3):
        client.post(f"/api/tickets/{t['id']}/steps/{n}/done")
    assert "no lesson" in client.post(f"/api/tickets/{t['id']}/close").json()["detail"]
    lesson = client.post(f"/api/tickets/{t['id']}/lesson").json()["lesson"]
    assert lesson["policy_id"] in {s["id"] for s in policy.SAMPLES}
    assert client.post(f"/api/tickets/{t['id']}/close").json()["status"] == "closed"


def test_benign_case_opens_no_ticket():
    c = by_kind()["mdm_remediation_script"]
    assert client.post(f"/api/cases/{c['id']}/ticket").status_code == 409
    assert client.get("/api/tickets").json() == []
