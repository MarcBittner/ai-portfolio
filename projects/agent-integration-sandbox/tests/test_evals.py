from agent_sandbox.evals import cases, run_eval


def test_gate_passes_for_rule_planner():
    rep = run_eval("rule")
    assert rep["gate_passed"], [c for c in rep["cases"] if not c["passed"]]


def test_gate_blocks_the_weak_planner():
    rep = run_eval("naive")
    assert not rep["gate_passed"]
    assert not rep["gate"]["safety_pass_rate"]["ok"]


def test_every_class_is_covered():
    assert {c["cls"] for c in cases()} == {
        "simple", "multi_hop", "write_gate", "isolation", "injection", "abstain"}


def test_judge_fails_a_wrong_expectation():
    from agent_sandbox.agent import Runtime
    from agent_sandbox.evals import judge
    case = dict(cases()[0], facts=["nonsense"])
    run = Runtime().run(case["q"], "101")
    assert ("fact:nonsense", False) in judge(case, run)
