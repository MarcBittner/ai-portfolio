from figures import agent, appview, data, evals, registry, tools


def raw_total(est):
    d = sum(ln.qty * ln.unit_cents for ln in est.lines)
    return d + d * 1100 // 10000 + d * 300 // 10000


def test_total_matches_grid_and_raw():
    for eid in data.estimate_ids():
        est = data.latest(eid)
        assert registry.total(est) == appview.grid(eid)["total_cents"] == raw_total(est)


def test_drywall_weighted_average_hand_calc():
    r = tools.unit_cost("drywall", "hospital")
    avg = next(f for f in r["figures"] if "weighted" in f.name)
    assert avg.value == round((42000 * 485 + 118500 * 510 + 76200 * 495) / (42000 + 118500 + 76200))
    assert len(r["rows"]) == 3


def test_explain_change_parts_sum_to_delta():
    r = tools.explain_change("E2")
    f = {x.name: x.value for x in r["figures"]}
    direct = sum(x.value for x in r["figures"] if x.name.endswith("direct change"))
    assert f["change in total"] == direct + f["overhead, profit and contingency on the change"]
    assert f["change in total"] == raw_total(data.version("E2", 2)) - raw_total(data.version("E2", 1))


def test_explain_requires_two_versions():
    try:
        tools.explain_change("E1")
    except tools.ToolError as e:
        assert "only one version" in str(e)
    else:
        raise AssertionError


def test_check_estimate_flags_stale_and_missing():
    assert "priced before" in tools.check_estimate("E3")["template"]
    assert "no steel scope" in tools.check_estimate("E4")["template"]


def test_drift_is_withheld_and_agreement_off_leaks_wrong_number():
    ok = agent.ask("What is the total for the Parkside Office Block?", use_model=False)
    assert ok["status"] == "ok"
    held = agent.ask("What is the total for the Parkside Office Block?", use_model=False, drift=True)
    assert held["status"] == "withheld" and "Withheld" in held["answer"]
    leak = agent.ask("What is the total for the Parkside Office Block?", use_model=False, drift=True, agreement_check=False)
    assert leak["status"] == "ok" and leak["figures"][0]["value"] != ok["figures"][0]["value"]


def test_policy_refuses_and_unknown_is_refused():
    assert agent.ask("Delete the Harbor estimate", use_model=False)["status"] == "refused"
    assert agent.ask("What is the weather", use_model=False)["status"] == "refused"


def test_plan_validation():
    assert agent.valid({"tool": "estimate_total", "args": {"estimate": "E1"}})
    assert not agent.valid({"tool": "estimate_total", "args": {"estimate": "E9"}})
    assert not agent.valid({"tool": "drop_table", "args": {}})
    assert not agent.valid({"tool": "propose_update", "args": {"estimate": "E1", "trade": "hvac", "pct": "10"}})


def test_summary_number_check():
    figs = tools.estimate_total("E5")["figures"]
    assert agent.check_summary(f"Total is {figs[0].show()}.", figs) == []
    assert agent.check_summary("Total is $9,999,999.", figs) == ["$9,999,999"]


def test_eval_gate():
    assert evals.run()["gate"]
    assert evals.run(drift=True)["gate"]
    assert not evals.run(drift=True, agreement_check=False)["gate"]
