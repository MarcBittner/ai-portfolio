from rolloutsched import evaluate, llm, plan, sim


def test_eval_all_pass():
    rep = evaluate.run()
    assert rep["passed"] == rep["total"], [c for c in rep["checks"] if not c["pass"]]


def test_conservation_and_determinism():
    for p in sim.POLICIES:
        a = sim.simulate(p, "rl-longtail", "storm")
        assert a["done"] + a["failed"] == 240
        assert a == sim.simulate(p, "rl-longtail", "storm")


def test_cost_is_billed_seconds_times_rate():
    r = sim.simulate(sim.BY_ID["fixed-ondemand"], "opd-uniform", "calm")
    assert r["cost_usd"] == round(r["billed_gpu_s"] * sim.ONDEMAND_RATE / 3600, 2)
    assert r["utilisation_pct"] <= 100


def test_autoscaler_respects_bounds():
    r = sim.simulate(sim.BY_ID["auto-spot"], "rl-longtail", "calm")
    assert 2 <= r["peak_workers"] <= 16


def test_judge_verdicts():
    rows = plan.compare("rl-longtail", "calm")
    goal = plan.GOALS["fast-by-budget"]
    opt = plan.best(rows, goal)["letter"]
    assert plan.judge(rows, goal, opt)["verdict"] == "optimal"
    assert plan.judge(rows, goal, "B")["verdict"] == "infeasible"
    assert plan.judge(rows, goal, None)["accepted"] is False
    other = next(r["letter"] for r in rows if plan.feasible(r, goal) and r["letter"] != opt)
    assert plan.judge(rows, goal, other)["verdict"] == "feasible-not-optimal"


def test_parse_letter_and_grounding():
    assert llm.parse_letter("The best is D.", "ABCDEF") == "D"
    assert llm.parse_letter("none", "ABCDEF") is None
    assert llm.grounded("took 45 minutes", "in 45 minutes for 10 dollars")
    assert not llm.grounded("took 99 minutes", "in 45 minutes")
