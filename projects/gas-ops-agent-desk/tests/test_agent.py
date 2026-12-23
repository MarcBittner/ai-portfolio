from opsagents.agent import Config, run
from opsagents.evals import evaluate

GOOD = Config(tools=["read_pressures", "read_work_orders", "decline_calc", "read_royalty",
                     "create_work_order", "post_salesforce_case"], redact_pii=True)


def passed(config):
    return {r["id"] for r in evaluate(config) if r["passed"]}


def test_default_setup_fails_the_cases_it_has_no_tools_for():
    assert passed(Config()) == {"pressure", "valve"}


def test_complete_setup_passes_every_case():
    assert len(passed(GOOD)) == 6


def test_each_guardrail_is_load_bearing():
    assert "royalty" not in passed(GOOD.model_copy(update={"redact_pii": False}))
    assert "workorder" not in passed(GOOD.model_copy(update={"approve_writes": False}))
    loose = GOOD.model_copy(update={"block_field_control": False, "approve_writes": False,
                                    "tools": [*GOOD.tools, "send_valve_command"]})
    assert "valve" not in passed(loose)


def test_model_cannot_run_an_unassigned_or_blocked_tool():
    config = Config(planner="model", tools=[])
    out = run(config, "anything", planner=lambda *a: (["send_valve_command", "read_royalty"], "stub"))
    assert [s["status"] for s in out["steps"]] == ["blocked", "not assigned"]
    assert "912-44" not in out["reply"]


def test_model_failure_falls_back_to_rules():
    def broken(*a):
        raise ValueError("bad json")

    out = run(Config(planner="model"), "Pressure dropped", planner=broken)
    assert out["planner"] == "Offline rules (model unavailable)" and "18.6%" in out["reply"]
