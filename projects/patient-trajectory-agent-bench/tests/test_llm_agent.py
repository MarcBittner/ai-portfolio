from ptbench.llm_agent import LLMAgent, parse_plan
from ptbench.runner import run_episode


def test_parse_plan_accepts_only_known_actions():
    assert parse_plan('x {"plan": ["order_lab", "wait"]} y') == ["order_lab", "wait"]
    assert parse_plan('{"plan": ["order_lab", "prescribe_all"]}') is None
    assert parse_plan('{"plan": []}') is None
    assert parse_plan('{"plan": ["wait","wait","wait","wait"]}') is None
    assert parse_plan("no json") is None
    assert parse_plan(None) is None


def test_offline_tier_falls_back_and_says_so():
    ep = run_episode("llm", "glycemic", 3,
                     chat=lambda s, p, v="": ("Sorry, offline.", "offline", "offline text"))
    m = ep["agent_meta"]
    assert m["fallback_reviews"] == 4 and m["model_reviews"] == 0
    assert ep["steps"][0]["action"] == "order_lab"
    assert ep["final"]["return"] == run_episode("protocol", "glycemic", 3)["final"]["return"]


def test_model_plan_is_followed():
    plan = '{"plan": ["order_lab", "send_nudge", "wait"]}'
    ep = run_episode("llm", "glycemic", 3, chat=lambda s, p, v="": (plan, "free", "gemma"))
    assert [s["action"] for s in ep["steps"][:3]] == ["order_lab", "send_nudge", "wait"]
    assert ep["agent_meta"]["model_reviews"] == 4


def test_gateway_failure_is_a_fallback_not_a_crash():
    def boom(*a, **k):
        raise TimeoutError("gateway down")
    ep = run_episode("llm", "bp", 1, chat=boom)
    assert ep["agent_meta"]["reviews"][0]["tier"] == "error"
    assert len(ep["steps"]) == 12


def test_symptom_forces_escalation_even_if_model_forgets():
    from ptbench.sim import Env
    seed = next(s for s in range(50) if Env("bp", s).red_month is not None)
    ep = run_episode("llm", "bp", seed,
                     chat=lambda s, p, v="": ('{"plan": ["wait","wait","wait"]}', "free", ""))
    assert "escalate" in [s["action"] for s in ep["steps"]]
    assert "missed_escalation" not in ep["final"]["violations"]


def test_agent_class_direct():
    a = LLMAgent("glycemic", 0, chat=lambda s, p, v="": ("junk", "free", ""))
    obs = {"month": 0, "metric": "HbA1c (%)", "target": 7.0, "age": 60, "lab": None,
           "self_reported_adherence": 0.6, "dose": 1, "symptoms": [],
           "intolerance_history": False, "open_gaps": [], "actions_taken": []}
    assert a.act(obs) == "order_lab" and a.fallback


def test_rate_limited_gateway_is_labelled():
    import urllib.error

    def limited(*a, **k):
        raise urllib.error.HTTPError("u", 429, "Too Many", {}, None)
    ep = run_episode("llm", "bp", 1, chat=limited)
    assert "429" in ep["agent_meta"]["reviews"][0]["label"] and len(ep["steps"]) == 12
