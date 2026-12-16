import pytest
from fastapi.testclient import TestClient

from artifactdemo import api, netlist, physics, review, sample

CAP = "decoupling:U3:+1V8"
POWER = review.REVIEWERS["power"]["name"]
SIGNAL = review.REVIEWERS["signal"]["name"]


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    monkeypatch.setattr(api, "sessions", review.Sessions())
    return TestClient(api.app)


def propose(client, finding_id):
    r = client.post("/api/proposals", json={"finding_id": finding_id})
    assert r.status_code == 201
    return r.json()


def approve(client, p, reviewer):
    return client.post(f"/api/proposals/{p['id']}/decision", json={"decision": "approve", "reviewer": reviewer})


def reviewer_for(p):
    return review.REVIEWERS[review.KIND_OF_RULE[p["rule"]]]["name"]


def test_boot(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_seeded_design_yields_five_findings(client):
    s = client.get("/api/state").json()
    assert sorted(f["rule"] for f in s["findings"]) == sorted(r for r, _, _ in physics.RULES)
    assert len(s["findings"]) == 5
    assert all(f["ref"] in s["layout"]["parts"] or f["ref"] in s["design"]["nets"] for f in s["findings"])
    assert set(s["layout"]["parts"]) == set(sample.PARTS)


def test_sample_netlist_parses():
    assert set(netlist.parse(sample.netlist())["parts"]) == set(sample.PARTS)


def test_proposed_cap_clears_only_the_bypass_rule(client):
    p = propose(client, CAP)
    assert p["source"] == "rules" and p["label"] == "Rules engine (no model)"
    assert p["ghost"]["added"] == ["C4"] and p["ghost"]["positions"]["C4"]
    r = client.post(f"/api/proposals/{p['id']}/recheck").json()
    by_rule = {x["rule"]: x for x in r["rules"]}
    assert by_rule["decoupling"]["status"] == "pass"
    assert all(x["status"] == "fail" and not x["changed"] for k, x in by_rule.items() if k != "decoupling")
    assert r["passed"] and r["new_findings"] == [] and r["remaining"] == 4


def test_pullup_fix_is_a_value_change(client):
    p = propose(client, "i2c-pullup:R1:I2C_SDA")
    assert p["change"]["action"] == "set_value" and p["ghost"]["changed"] == ["R1"]


def test_approval_needs_the_required_reviewer(client):
    p = propose(client, CAP)
    wrong = approve(client, p, POWER)
    assert wrong.status_code == 403 and SIGNAL in wrong.json()["detail"]
    assert client.post(f"/api/proposals/{p['id']}/decision", json={"decision": "approve"}).status_code == 422
    blank = {"decision": "approve", "reviewer": ""}
    assert client.post(f"/api/proposals/{p['id']}/decision", json=blank).status_code == 422
    assert len(client.get("/api/state").json()["checkpoints"]) == 1


def test_approval_creates_checkpoint_with_diff(client):
    p = propose(client, CAP)
    s = approve(client, p, SIGNAL).json()
    v2 = s["checkpoints"][-1]
    assert v2["id"] == "v2" and v2["reviewer"] == SIGNAL
    assert [d["kind"] for d in v2["diff"]] == ["added"] and v2["diff"][0]["ref"] == "C4"
    assert "+1V8" in v2["diff"][0]["detail"]
    assert not any(f["rule"] == "decoupling" for f in s["findings"])
    assert approve(client, p, SIGNAL).status_code == 409


def test_reject_leaves_design_and_drops_ghost(client):
    p = propose(client, CAP)
    r = client.post(f"/api/proposals/{p['id']}/decision", json={"decision": "reject", "reviewer": SIGNAL})
    s = r.json()
    assert len(s["design"]["parts"]) == len(sample.PARTS) and len(s["checkpoints"]) == 1
    assert next(x for x in s["proposals"] if x["id"] == p["id"])["ghost"] is None
    assert any(f["id"] == CAP for f in s["findings"])


def test_bom_export_blocked_until_findings_clear(client):
    assert client.get("/api/bom/export").status_code == 409
    assert client.get("/api/state").json()["bom"]["gate"] == "blocked"
    for f in client.get("/api/state").json()["findings"]:
        p = propose(client, f["id"])
        assert p["verified"], f["id"]
        assert approve(client, p, reviewer_for(p)).status_code == 200
    s = client.get("/api/state").json()
    assert s["findings"] == [] and s["bom"]["gate"] == "open" and len(s["checkpoints"]) == 6
    out = client.get("/api/bom/export")
    assert out.status_code == 200 and "C4" in out.text


def test_sessions_are_isolated(client):
    p = propose(client, CAP)
    approve(client, p, SIGNAL)
    other = TestClient(api.app)
    assert len(other.get("/api/state").json()["checkpoints"]) == 1
    assert len(client.get("/api/state").json()["checkpoints"]) == 2


def test_reset_restores_the_seed(client):
    approve(client, propose(client, CAP), SIGNAL)
    s = client.post("/api/reset").json()
    assert len(s["findings"]) == 5 and len(s["checkpoints"]) == 1 and s["proposals"] == []


def test_model_answer_that_fails_checks_is_discarded(client, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    answer = {"text": '{"action":"set_value","ref":"R1","value":"47k","reason":"x"}', "error": None}
    monkeypatch.setattr(api.proposer.llm, "chat", lambda *a: answer)
    r = client.post("/api/proposals", json={"finding_id": "i2c-pullup:R1:I2C_SDA", "use_model": True}).json()
    assert r["source"] == "rules" and "thrown away" in r["note"]


def test_model_answer_that_passes_is_labelled(client, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    answer = {"text": '{"action":"set_value","ref":"R1","value":"3k3","reason":"faster edge"}', "error": None}
    monkeypatch.setattr(api.proposer.llm, "chat", lambda *a: answer)
    r = client.post("/api/proposals", json={"finding_id": "i2c-pullup:R1:I2C_SDA", "use_model": True}).json()
    assert r["source"] == "model" and r["reason"] == "faster edge"


def test_unknown_finding_is_404(client):
    assert client.post("/api/proposals", json={"finding_id": "nope"}).status_code == 404


def test_server_keeps_idle_connections_past_the_walk_gap():
    from pathlib import Path

    cmd = (Path(__file__).parent.parent / "Dockerfile").read_text()
    assert "--timeout-keep-alive 120" in cmd
