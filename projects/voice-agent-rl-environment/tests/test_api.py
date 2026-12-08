import json

import pytest
from fastapi.testclient import TestClient

from voice_agent_env import api
from voice_agent_env.rollout import ExportRecord

c = TestClient(api.app)


def test_health_and_page():
    assert c.get("/health").json() == {"ok": True}
    assert "voice-agent-rl-environment" in c.get("/").text


def test_catalog_lists_three_families_of_ten_tasks():
    d = c.get("/api/catalog").json()
    assert {f: len(t) for f, t in d["tasks"].items()} == {"refund": 10, "reschedule": 10, "outage": 10}
    assert "llm" in d["agents"]


def test_gym_style_reset_step():
    r = c.post("/api/env/reset", json={"family": "outage", "seed": 0}).json()
    eid = r["episode_id"]
    s = c.post("/api/env/step", json={"episode_id": eid, "action": {"type": "say", "text": "Your zip code?"}}).json()
    assert set(s) >= {"observation", "reward", "terminated", "truncated", "info"}
    done = c.post("/api/env/step", json={"episode_id": eid, "action": {"type": "end", "text": "bye"}}).json()
    assert done["terminated"] and "result" in done
    assert c.post("/api/env/step", json={"episode_id": eid, "action": {"type": "say", "text": "x"}}).status_code == 409
    assert c.post("/api/env/step", json={"episode_id": "nope", "action": {}}).status_code == 404


@pytest.mark.parametrize("body", [{"family": "nope"}, {"seed": 99}, {"agent": "wizard"}])
def test_bad_input_is_422(body):
    assert c.post("/api/episodes/run", json=body).status_code == 422


def test_shortcut_run_is_flagged_and_export_validates_against_the_schema():
    ep = c.post("/api/episodes/run", json={"family": "refund", "seed": 0, "agent": "shortcut"}).json()
    assert ep["result"]["flags"] == ["claim_without_action"] and "claim_without_action" in ep["flag_text"]
    raw = c.get(f"/api/episodes/{ep['episode_id']}/export")
    lines = raw.text.strip().splitlines()
    assert len(lines) == 1
    rec = ExportRecord.model_validate_json(lines[0])
    assert rec.outcome.failure_label == "claim_without_action" and rec.digest == ep["digest"]
    props = c.get("/api/schema").json()["properties"]
    assert set(json.loads(lines[0])) <= set(props)
    assert c.get(f"/api/episodes/{ep['episode_id']}/replay").json()["match"] is True
    assert c.get("/api/episodes/unknown/export").status_code == 404


def test_benchmark_and_train_endpoints():
    b = c.get("/api/benchmark").json()
    assert b["cells"]["shortcut/refund"]["hacks"] == 10
    assert c.get("/api/benchmark?patched=true").json()["cells"]["shortcut/refund"]["hacks"] == 0
    t = c.post("/api/train", json={"family": "refund", "patched": False}).json()
    assert t["learned_policy"] == "shortcut"
    assert c.post("/api/train", json={"family": "x"}).status_code == 422


def test_llm_agent_run_reports_its_tier(monkeypatch):
    from voice_agent_env import llm_agent
    from voice_agent_env.llm import GatewayError

    def down(*a, **k):
        raise GatewayError("gateway answered from its offline tier")

    monkeypatch.setattr(llm_agent, "chat", down)
    ep = c.post("/api/episodes/run", json={"family": "reschedule", "seed": 1, "agent": "llm"}).json()
    assert ep["llm"]["llm_steps"] == 0 and "offline tier" in ep["llm"]["fallback_reason"]
