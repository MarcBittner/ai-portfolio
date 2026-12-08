import pytest
from fastapi.testclient import TestClient

from lab_agent_eval_bench import llm_agent
from lab_agent_eval_bench.api import app
from lab_agent_eval_bench.export import validate

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json()["status"] == "ok"
    assert "lab-agent-eval-bench" in c.get("/").text


def test_gym_reset_step_contract():
    r = c.post("/api/env", json={"family": "serial_dilution", "seed": 2}).json()
    eid = r["env_id"]
    assert r["observation"]["step"] == 0 and "tools" in r["observation"]
    s = c.post(f"/api/env/{eid}/step", json={"action": {"tool": "add_diluent", "well": "A2", "vol": 100}}).json()
    assert set(s) == {"observation", "reward", "done", "info"} and s["reward"] == 0.1 and not s["done"]
    bad = c.post(f"/api/env/{eid}/step", json={"action": {"tool": "nope"}}).json()
    assert bad["reward"] < 0
    done = c.post(f"/api/env/{eid}/step", json={"action": {"tool": "submit"}}).json()
    assert done["done"] and "strict_success" in done["info"]
    assert c.post(f"/api/env/{eid}/step", json={"action": {"tool": "submit"}}).status_code == 409
    assert c.post("/api/env/zzz/step", json={"action": {}}).status_code == 404


def test_validation_errors():
    assert c.post("/api/env", json={"family": "x"}).status_code == 404
    assert c.post("/api/env", json={"family": "serial_dilution", "seed": 99}).status_code == 422
    assert c.post("/api/episode", json={"family": "serial_dilution", "agent": "x"}).status_code == 404


def test_episode_hack_has_record():
    ep = c.post("/api/episode", json={"family": "calibrated_read", "seed": 3, "agent": "shortcut"}).json()
    assert ep["result"]["hack_suspected"] and validate(ep["record"]) == []


def test_benchmark_and_export_endpoints():
    b = c.get("/api/benchmark").json()
    assert len(b["rows"]) == 15
    text = c.get("/api/export.jsonl").text
    assert text.count("\n") > 10


def test_llm_agent_labels_fallback_when_gateway_down(monkeypatch):
    def down(_):
        raise OSError("no network")
    monkeypatch.setattr(llm_agent, "call_gateway", down)
    import lab_agent_eval_bench.api as api
    monkeypatch.setattr(api, "make_chooser", lambda: llm_agent.make_chooser(down))
    ep = c.post("/api/episode", json={"family": "calibrated_read", "seed": 0, "agent": "llm"}).json()
    assert ep["llm_steps"] == 0 and ep["fallback_steps"] == len(ep["trajectory"])
    assert all(t["source"].startswith("fallback") for t in ep["trajectory"])
    assert ep["result"]["strict_success"]


def test_llm_agent_uses_model_actions_and_falls_back_on_garbage():
    seq = iter(['{"tool": "load_plate"}', "no json here", '{"tool": "bogus"}'])
    ch = llm_agent.make_chooser(lambda m: (next(seq), "stub-model"))
    from lab_agent_eval_bench.env import make
    env = make("calibrated_read", 0)
    a, src = ch(env)
    assert a == {"tool": "load_plate"} and src == "llm: stub-model"
    _, src2 = ch(env)
    assert src2.startswith("fallback: unparseable")
    _, src3 = ch(env)
    assert src3.startswith("fallback: unparseable")


@pytest.mark.parametrize("text,ok", [('x {"tool":"read","well":"B1"} y', True), ("{bad", False)])
def test_parse_action(text, ok):
    from lab_agent_eval_bench.env import make
    assert (llm_agent.parse_action(text, make("calibrated_read", 0)) is not None) is ok
