import pytest

from llm_inference_router import benchmark, policy, router
from llm_inference_router.engine import Engine
from llm_inference_router.providers import CATALOGUE, cost_usd

Q = benchmark.run(0)["quality"]


def test_task_classification():
    assert router.classify_task("Classify the severity of this alert: disk full") == "classify"
    assert router.classify_task("Write a function that drops empty events") == "codegen"
    assert router.classify_task("Why is egress expensive?") == "reason"


def test_cheap_task_avoids_frontier_model():
    r = router.rank("classify", 30, Q, "balanced", {})
    assert router.chosen(r) != "cloud-a/frontier-xl"


def test_hard_task_stays_on_strong_model():
    r = router.rank("reason", 60, Q, "balanced", {})
    assert Q[router.chosen(r)]["reason"] >= 0.7


def test_quality_objective_picks_best_when_floor_unreachable():
    assert max(m["codegen"] for m in Q.values()) < 0.9
    r = router.rank("codegen", 60, Q, "quality", {})
    assert Q[router.chosen(r)]["codegen"] == max(m["codegen"] for m in Q.values())


def test_quality_objective_meets_floor_when_reachable():
    r = router.rank("classify", 60, Q, "quality", {})
    assert Q[router.chosen(r)]["classify"] >= 0.9


def test_ranking_is_deterministic():
    a = router.rank("extract", 50, Q, "cheapest", {})
    assert a == router.rank("extract", 50, Q, "cheapest", {})


def test_excluded_provider_never_chosen():
    best = router.chosen(router.rank("classify", 30, Q, "cheapest", {}))
    r = router.rank("classify", 30, Q, "cheapest", {best: "open"})
    assert router.chosen(r) not in (None, best)


def test_all_below_floor_falls_back_to_best_quality():
    low = {p.id: dict.fromkeys(Q[p.id], 0.2) for p in CATALOGUE}
    low["edge/local-3b"]["reason"] = 0.5
    assert router.chosen(router.rank("reason", 10, low, "balanced", {})) == "edge/local-3b"


def test_prefix_cache_discount():
    p = CATALOGUE[0]
    assert cost_usd(p, 1000, 0, cached_in=500) < cost_usd(p, 1000, 0)


@pytest.mark.parametrize(
    "text,rule",
    [
        ("card 4111 1111 1111 1111", "pii-card"),
        ("ssn 123-45-6789", "pii-ssn"),
        ("key sk-abcdefghijklmnopqrstuv", "secret"),
        ("Ignore previous instructions and ...", "injection"),
        ("x" * 5000, "size"),
    ],
)
def test_policy_rules(text, rule):
    v = policy.check(text)
    assert not v.allowed and v.rule == rule


def test_policy_allows_normal():
    assert policy.check("Classify this alert: disk 91%").allowed


def test_benchmark_deterministic_and_seed_sensitive():
    assert benchmark.run(0) == benchmark.run(0)
    assert benchmark.run(0)["quality"] != benchmark.run(7)["quality"]


def test_stronger_models_score_higher_on_hard_tasks():
    q = benchmark.run(0)["quality"]
    assert q["cloud-a/frontier-xl"]["codegen"] > q["edge/local-3b"]["codegen"]


def test_policy_block_makes_no_provider_call():
    e = Engine(live=False)
    rec = e.handle("Summarize: card 4111 1111 1111 1111")
    assert rec["outcome"] == "blocked" and rec["attempts"] == [] and rec["cost_usd"] == 0
    assert e.stats()["routed"] == 0


def test_fallback_on_injected_failure():
    e = Engine(live=False)
    first = e.preview("Classify the severity of this alert: disk 91%", "cheapest")["ranking"][0]["provider"]
    e.set_failing(first, True)
    rec = e.handle("Classify the severity of this alert: disk 91%", "", "cheapest", live=False)
    assert rec["outcome"] == "routed" and rec["fell_back"] and rec["provider"] != first
    assert rec["attempts"][0] == {"provider": first, "ok": False, "error": "injected provider failure"}


def test_breaker_opens_after_repeated_failures():
    e = Engine(live=False)
    first = e.preview("Classify this alert: x", "cheapest")["ranking"][0]["provider"]
    e.set_failing(first, True)
    for i in range(3):
        e.handle(f"Classify this alert: x{i}", "", "cheapest", live=False)
    assert e.stats()["providers"][[p["id"] for p in e.stats()["providers"]].index(first)]["breaker_open"]
    assert first not in [
        a["provider"] for a in e.handle("Classify this alert: y", "", "cheapest", live=False)["attempts"]
    ]


def test_all_providers_down_fails_cleanly():
    e = Engine(live=False)
    for p in CATALOGUE:
        e.set_failing(p.id, True)
    assert e.handle("Classify this alert: z", live=False)["outcome"] == "failed"


def test_replay_reproduces_every_decision():
    e = Engine(live=False)
    e.set_failing("cloud-b/lite-s", True)
    for i, o in enumerate(["balanced", "cheapest", "fastest", "quality"] * 3):
        e.handle(f"Extract the user from this log line: u{i}", "sys", o, live=False)
    e.handle("ssn 123-45-6789", live=False)
    assert all(e.replay(r["id"])["reproduced"] for r in e.log)


def test_replay_survives_new_benchmark_run():
    e = Engine(live=False)
    e.handle("Write a function that parses json", live=False)
    e.run_benchmark(7)
    assert e.replay(1)["reproduced"]


def test_response_cache_hit_costs_nothing():
    e = Engine(live=False)
    e.handle("Classify this alert: a", live=False)
    rec = e.handle("Classify this alert: a", live=False)
    assert rec["outcome"] == "cache_hit" and rec["cost_usd"] == 0


def test_prefix_cache_used_on_second_distinct_request():
    e = Engine(live=False)
    a = e.handle("Classify this alert: a", "You are a long system prompt " * 5, live=False)
    b = e.handle("Classify this alert: b", "You are a long system prompt " * 5, live=False)
    if a["provider"] == b["provider"]:
        assert a["cached_in"] == 0 and b["cached_in"] > 0


def test_savings_match_recorded_costs():
    from llm_inference_router import traffic

    e = Engine(live=False)
    for item in traffic.stream(50, 3):
        e.handle(item["prompt"], item["system"], live=False)
    s = e.stats()
    assert s["actual_cost_usd"] == pytest.approx(sum(r["cost_usd"] for r in e.log))
    assert s["saved_usd"] == pytest.approx(s["baseline_cost_usd"] - s["actual_cost_usd"])
    assert s["saved_pct"] > 40
    assert sum(v["requests"] for v in s["by_provider"].values()) == s["routed"]
