import pytest

from agentspans import analyze, diagnosis_llm, evaluate, fleet, runbooks


@pytest.mark.parametrize("sid,cause", [("tool-timeouts", "tool_failure"), ("agent-loop", "agent_loop"),
                                       ("slow-model", "model_slowdown"), ("noise", "no_fault")])
def test_each_scenario_is_diagnosed(sid, cause):
    assert analyze.diagnose(fleet.window(sid))["cause"] == cause


def test_spans_follow_genai_conventions_and_nest_under_the_run():
    spans = next(iter(fleet.window("tool-timeouts").values()))
    root, children = spans[0], spans[1:]
    assert root["attrs"]["gen_ai.operation.name"] == "invoke_agent"
    assert children and all(c["parent_id"] == root["span_id"] for c in children)
    assert root["attrs"]["app.cost_usd"] == pytest.approx(sum(c["attrs"].get("app.cost_usd", 0) for c in children))


def test_generation_is_deterministic():
    assert fleet.generate("agent_loop", "x") == fleet.generate("agent_loop", "x")


def test_evidence_points_at_real_traces():
    traces = fleet.window("agent-loop")
    assert all(e["trace_id"] in traces for e in analyze.diagnose(traces)["evidence"])


def test_keeping_errors_keeps_every_error_trace_even_at_zero_percent():
    r = analyze.sampling_report(fleet.window("tool-timeouts"), 0.0, True, False, False)
    assert r["error_traces_kept"] == r["error_traces"] > 0


def test_dropping_the_keep_rules_loses_error_traces():
    r = analyze.sampling_report(fleet.window("tool-timeouts"), 0.01, False, False, False)
    assert r["error_traces_kept"] < r["error_traces"]


def test_full_sampling_matches_the_truth():
    r = analyze.sampling_report(fleet.window("agent-loop"), 1.0, True, True, True)
    assert r["error_rate_estimated"] == pytest.approx(r["error_rate_true"])
    assert r["alerts_still_firing"] == r["alerts_expected"] and r["false_alerts"] == 0


def test_only_the_reversible_runbook_runs_by_itself():
    assert runbooks.plan("tool_failure", None)["status"] == "ran_automatically"
    assert runbooks.plan("agent_loop", "agent_loop")["status"] == "needs_approval"


def test_model_disagreement_stops_the_automatic_run():
    assert runbooks.plan("tool_failure", "model_slowdown")["status"] == "needs_approval"


def test_model_answer_is_checked():
    ev = [{"id": "e1"}]
    assert diagnosis_llm.check("CAUSE: agent_loop\nWHY: It loops [e1].", ev)["cause"] == "agent_loop"
    for bad in ("CAUSE: dns\nWHY: x [e1]", "CAUSE: agent_loop\nWHY: x [e9]", "CAUSE: agent_loop\nWHY: x", "it loops [e1]"):
        with pytest.raises(ValueError):
            diagnosis_llm.check(bad, ev)


def test_eval_covers_every_class():
    r = evaluate.report()
    assert [row["total"] for row in r["rows"]] == [12] * 4
    assert r["error_traces_kept_at_5pct"] == r["error_traces"]
