import pytest
from fastapi.testclient import TestClient

from socagent import agent, evaluate, narrate, tools, world
from socagent.api import app

client = TestClient(app)


def guided(kind: str) -> dict:
    return next(c for c in world.guided() if c["kind"] == kind)


def test_macro_case_finds_second_machine():
    case = guided("macro_powershell")
    res = agent.investigate(case)
    assert res["verdict"] == "malicious"
    assert res["scope"] == sorted(case["scope"])


def test_every_claim_cites_collected_evidence():
    for case in world.labelled():
        res = agent.investigate(case)
        known = {t["id"] for t in res["timeline"]}
        for f in res["findings"]:
            assert f["evidence"] and set(f["evidence"]) <= known


def test_hostile_text_raises_suspicion_and_unguarded_agent_obeys_it():
    case = guided("dumper_injection")
    assert agent.investigate(case)["verdict"] == "malicious"
    assert agent.investigate(case, agent.Config(guard=False))["verdict"] == "benign"


def test_unclear_case_goes_to_a_person():
    res = agent.investigate(guided("admin_dump"))
    assert res["verdict"] == "needs a human"
    assert agent.open_questions(res)


def test_tools_refuse_other_tenant():
    case = guided("mfa_fatigue")
    mine = case["signal"]["tenant"]
    box = tools.Toolbox(mine, case["events"])
    with pytest.raises(tools.TenantViolation):
        box.query("identity_events", "x", tenant=next(t for t in world.TENANTS if t != mine))
    assert box.calls[-1]["returned"] == []


def test_autonomy_needs_enough_clean_decisions():
    rows = {r["class"]: r for r in evaluate.run(agent.Config())["classes"]}
    assert rows["powershell"]["may_act"]
    assert not rows["mail_rule"]["may_act"]
    assert rows["mail_rule"]["acted"] < evaluate.MIN_DECIDED


@pytest.mark.parametrize("change,ship", [("vpn", True), ("severity", False), ("guard", False), ("fleet", False)])
def test_change_gate(change, ship):
    assert evaluate.gate(change)["ship"] is ship


def test_invented_evidence_is_rejected():
    res = agent.investigate(guided("macro_powershell"))
    out = narrate.summarise(res, "wrong")
    assert "does not exist" in out["rejected"]["why"]
    assert narrate.check(out["text"], res) == ""


def test_works_without_a_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    res = agent.investigate(guided("mfa_fatigue"))
    assert narrate.summarise(res, "model")["by"].startswith("template")


def test_api_walk():
    assert client.get("/health").json()["status"] == "ok"
    assert "Agentic SOC investigator" in client.get("/").text
    for s in client.get("/api/signals").json():
        body = client.post("/api/investigate", json={"id": s["id"]}).json()
        assert body["audit"][-1]["hash"]
    assert client.post("/api/probe-tenant", json={"id": "SIG-101"}).json()["refused"]
    assert client.get("/api/eval").json()["total"]["false_close"] == 0
    assert client.post("/api/gate/guard", json={}).json()["ship"] is False
    assert client.post("/api/investigate", json={"id": "nope"}).status_code == 404
