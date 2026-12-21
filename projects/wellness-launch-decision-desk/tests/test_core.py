from launch_desk import catalog, decide


def verdict(fid):
    return decide.decide(catalog.BY_ID[fid])


def test_clean_win_ships_and_can_launch():
    d = verdict("F1")
    assert d["verdict"] == "ship" and d["can_launch"]
    assert [s["percent"] for s in decide.rollout(catalog.BY_ID["F1"])] == [1, 10, 50, 100]


def test_guardrail_breach_holds_despite_lift():
    d = verdict("F2")
    assert d["readout"]["lift_points"] > 0 and d["verdict"] == "hold"
    assert decide.rollout(catalog.BY_ID["F2"])[0]["stage"] == "blocked"


def test_small_sample_iterates():
    d = verdict("F3")
    assert d["verdict"] == "iterate" and "need 2000" in d["reasons"][0]


def test_flat_result_iterates_and_missing_checklist_blocks_launch():
    d = verdict("F4")
    assert d["verdict"] == "iterate" and not d["can_launch"]
    assert "Accessibility" in d["checklist_missing"][0]


def test_ship_with_missing_checklist_is_not_launchable():
    f = {**catalog.BY_ID["F1"], "checklist": {**catalog.BY_ID["F1"]["checklist"], "kill": False}}
    d = decide.decide(f)
    assert d["verdict"] == "ship" and not d["can_launch"]
    assert decide.rollout(f)[0]["stage"] == "blocked"
