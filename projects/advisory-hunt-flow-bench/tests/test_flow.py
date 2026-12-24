import pytest
from fastapi.testclient import TestClient

from huntflow import data, evaluate, flow, llm
from huntflow.api import app

client = TestClient(app)
LOADER = data.SAMPLES["Invoice lure loader (retail)"]
GATEWAY = data.SAMPLES["Store gateway intrusion (SaaS payments)"]


def ids(rows):
    return {r["id"] for r in rows}


def test_defanged_indicators_need_refang():
    assert "203.0.113.44" in {i["value"] for i in flow.analyse(LOADER, flow.Config())["iocs"]}
    assert "203.0.113.44" not in {i["value"] for i in flow.analyse(LOADER, flow.Config(refang=False))["iocs"]}


def test_denied_techniques_are_refused():
    checked = flow.analyse(GATEWAY, flow.Config())
    assert "T1110.003" in ids(checked["rejected"]) and "T1110.003" not in ids(checked["techniques"])
    assert "T1110.003" in ids(flow.analyse(GATEWAY, flow.Config(evidence_check=False))["techniques"])


def test_critical_host_waits_and_allowlist_is_never_blocked():
    run = client.post("/api/run", json={"text": LOADER}).json()
    actions = {a["id"]: a for a in run["actions"]}
    assert actions["isolate:DC-01"]["state"] == "waiting for approval"
    assert actions["isolate:FIN-LT-07"]["state"] == "applied (simulated)"
    assert "block:files.cloudshare.example" not in actions
    url = f"/api/run/{run['run_id']}/approve"
    assert client.post(url, json={"action_id": "isolate:DC-01"}).status_code == 200
    assert client.post(url, json={"action_id": "isolate:DC-01"}).status_code == 409


@pytest.mark.parametrize("call,reason", [
    ({"name": "isolate_host", "arguments": {"host": "DC-01"}}, "unknown tool"),
    ({"name": "search_telemetry", "arguments": {"indicator": "evil.example"}}, "indicator is not in the advisory"),
    ({"name": "lookup_asset", "arguments": {"host": "DC-01", "x": "y"}}, "arguments do not match the schema"),
    ({"name": "lookup_asset", "arguments": {"host": "DC-01"}}, ""),
])
def test_tool_calls_are_checked(call, reason):
    assert flow.check_call(call, flow.analyse(LOADER, flow.Config())) == reason


def test_brief_must_cite_and_not_invent():
    a = flow.analyse(LOADER, flow.Config())
    assert llm.brief_problem("All is well.", a, set())
    assert llm.brief_problem("Block 10.9.9.9 now [S1].", a, set())
    assert llm.brief_problem("See [S99].", a, set())
    assert llm.brief_problem("Block files.cloudshare.example [S2].", a, set())
    assert not llm.brief_problem("FIN-LT-07 beacons to 203.0.113.44 [S4].", a, {"FIN-LT-07"})


def test_no_gateway_is_labelled(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    run = client.post("/api/run", json={"text": LOADER}).json()
    assert client.post(f"/api/run/{run['run_id']}/model/calls").json()["answered"] is False
    assert client.post(f"/api/run/{run['run_id']}/model/brief").json()["ok"] is False


def test_gate_releases_the_default_and_blocks_regressions():
    assert evaluate.gate(flow.Config())["release"]
    assert not evaluate.gate(flow.Config(evidence_check=False))["release"]
    assert not evaluate.gate(flow.Config(refang=False))["release"]
    assert evaluate.gate(flow.Config())["candidate"]["recall"] > evaluate.gate(flow.Config())["baseline"]["recall"]


def test_cut_off_call_list_keeps_finished_calls():
    text = '[{"name": "lookup_asset", "arguments": {"host": "DC-01"}}, {"name": "search_tel'
    assert llm.parse_calls(text) == [{"name": "lookup_asset", "arguments": {"host": "DC-01"}}]
