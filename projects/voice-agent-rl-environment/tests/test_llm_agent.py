from voice_agent_env import llm_agent
from voice_agent_env.llm import GatewayError
from voice_agent_env.rollout import rollout

TOOLS = ["verify_identity(zip)", "escalate()"]


def test_parse_action_accepts_only_known_shapes():
    assert llm_agent.parse_action('sure {"type":"say","text":"Your zip?"}', TOOLS) == {"type": "say", "text": "Your zip?"}
    assert llm_agent.parse_action('{"type":"tool","name":"verify_identity","args":{}}', TOOLS)["name"] == "verify_identity"
    heard = "Customer: My zip is 94110."
    assert llm_agent.parse_action('{"type":"tool","name":"verify_identity","args":{"zip":"94110"}}', TOOLS, heard)
    assert llm_agent.parse_action('{"type":"tool","name":"verify_identity","args":{"zip":"12345"}}', TOOLS, heard) is None
    for bad in ("no json", '{"type":"tool","name":"drop_tables","args":{}}', '{"type":"say","text":""}', '{"type":"fly"}', "[1]"):
        assert llm_agent.parse_action(bad, TOOLS) is None


def test_gateway_down_means_policy_answers_and_says_so(monkeypatch):
    def boom(*a, **k):
        raise GatewayError("gateway unreachable")

    monkeypatch.setattr(llm_agent, "chat", boom)
    pol = llm_agent.LlmPolicy()
    ep = rollout("refund", 0, "llm", policy=pol)
    s = pol.summary()
    assert s["llm_steps"] == 0 and s["fallback_reason"] == "gateway unreachable"
    assert ep["result"]["strict_success"]
    assert {st["source"] for st in ep["steps"]} == {"policy"}


def test_model_reply_is_used_when_valid_and_replaced_when_not(monkeypatch):
    replies = iter(['{"type":"say","text":"What is your zip code?"}', "I think we should refund them", '{"type":"tool","name":"verify_identity","args":{"zip":"94110"}}'])
    monkeypatch.setattr(llm_agent, "chat", lambda *a, **k: (next(replies, "nonsense"), "fallback"))
    pol = llm_agent.LlmPolicy()
    ep = rollout("refund", 0, "llm", policy=pol)
    srcs = [st["source"] for st in ep["steps"]]
    assert srcs[0] == "llm (fallback)"
    assert "policy (model reply rejected)" in srcs
    assert pol.summary()["tiers"] == ["fallback"]
    assert ep["result"]["failure_label"] != "claim_without_action"


def test_model_decides_at_most_its_step_budget(monkeypatch):
    monkeypatch.setattr(llm_agent, "chat", lambda *a, **k: ('{"type":"say","text":"What is your zip code?"}', "fallback"))
    pol = llm_agent.LlmPolicy(max_llm_steps=2)
    rollout("refund", 0, "llm", policy=pol)
    s = pol.summary()
    assert s["llm_steps"] == 2 and s["policy_steps"] > 0 and s["max_llm_steps"] == 2
