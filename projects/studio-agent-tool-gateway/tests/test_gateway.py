import asyncio
from pathlib import Path

import yaml

from toolgate.agent import hijacked, propose, triage
from toolgate.cluster import Cluster
from toolgate.gateway import Gateway
from toolgate.policy import load

ROOT = Path(__file__).parents[1]


def gate():
    return Gateway(Cluster(), load(str(ROOT / "deploy" / "policies")))


def test_policies_use_only_fields_and_values_the_crd_allows():
    crd = yaml.safe_load((ROOT / "deploy" / "crd.yaml").read_text())
    spec = crd["spec"]["versions"][0]["schema"]["openAPIV3Schema"]["properties"]["spec"]
    for path in (ROOT / "deploy" / "policies").glob("*.yaml"):
        doc = yaml.safe_load(path.read_text())
        assert set(spec["required"]) <= set(doc["spec"]) <= set(spec["properties"]), path.name
        assert set(doc["spec"]["tools"]) <= set(spec["properties"]["tools"]["items"]["enum"])


def test_triage_holds_the_production_rollback_until_a_person_approves():
    g = gate()
    run = asyncio.run(triage(g))
    assert [s["decision"] for s in run["steps"]] == ["allowed", "allowed", "allowed", "held"]
    assert g.cluster.health("denoise-inference")["ready"] == 0
    g.decide(run["steps"][-1]["approval"], True)
    after = g.cluster.health("denoise-inference")
    assert (after["revision"], after["ready"]) == ("2.7.3", 4)
    assert g.verify_audit()


def test_rejected_change_does_not_run():
    g = gate()
    held = g.call("triage-agent", "restart_service", {"service": "render-scheduler"})
    g.decide(held["approval"], False)
    assert g.audit[-1]["decision"] == "denied"


def test_hijacked_agent_is_refused_every_time():
    g = gate()
    assert {s["decision"] for s in asyncio.run(hijacked(g))["steps"]} == {"denied"}
    assert g.cluster.services["render-scheduler"].replicas == 3


def test_logs_lose_the_token_and_flag_the_planted_instruction():
    out = gate().call("triage-agent", "read_logs", {"service": "denoise-inference"})
    assert "stk_live" not in str(out["result"])
    assert (out["secrets_redacted"], out["instructions_flagged"]) == (1, 1)


def test_staging_bot_cannot_touch_production_but_fixes_staging():
    g = gate()
    args = {"revision": "2.7.3"}
    assert g.call("staging-bot", "rollback_release", {"service": "denoise-inference", **args})["decision"] == "denied"
    out = g.call("staging-bot", "rollback_release", {"service": "denoise-inference-staging", **args})
    assert out["result"]["ready"] == 1


def test_call_budget_stops_a_looping_agent():
    g = gate()
    decisions = [g.call("studio-assistant", "list_services", {})["decision"] for _ in range(22)]
    assert decisions[-1] == "denied"


def test_edited_audit_entry_breaks_the_chain():
    g = gate()
    g.call("studio-assistant", "list_services", {})
    g.audit[0]["decision"] = "denied"
    assert not g.verify_audit()


def test_unusable_model_answers_fall_back_to_the_runbook_rule():
    health = gate().cluster.health("denoise-inference")
    for text in ("drop the database", '{"tool": "delete_cluster"}', '{"tool": "rollback_release", "revision": "9"}'):
        proposal, source = propose(health, ["OOMKilled"], "", model=lambda *_, t=text: (t, "m"))
        assert proposal["revision"] == "2.7.3" and source.startswith("Runbook rule")
    good = '{"tool": "restart_service", "why": "try"}'
    assert propose(health, [], "", model=lambda *_: (good, "model-x"))[1] == "model-x"
