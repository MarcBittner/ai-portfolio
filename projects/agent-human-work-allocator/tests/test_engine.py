from ahwa import draft, engine


def test_selftest_all_pass():
    assert all(r["ok"] for r in engine.selftest()), [r for r in engine.selftest() if not r["ok"]]


def test_workspace_commits_more_value():
    base = engine.plan()
    ws = engine.plan(frozenset({"phi_workspace"}))
    assert ws["value"] > base["value"] and ws["committed"] > base["committed"]
    assert base["bottleneck"] == "engineer hours"


def test_net_saving_subtracts_review_and_rework():
    e = engine.plan()["economics"]
    gross = sum(r["days"] * 8 for r in engine.plan()["items"] if r["status"] == "committed" and r["mode"] != "human")
    assert e["saved_hours"] < gross


def test_forced_phi_agent_is_blocked_with_reason():
    p = engine.plan(forced={"W4": "drafted"})
    row = next(r for r in p["items"] if r["id"] == "W4")
    assert p["blocked"] and row["status"] == "blocked" and "PHI" in row["gate_why"]


def test_baseline_and_merge_class():
    assert engine.baseline("Show diagnosis codes on the claim page")["cls"] == "phi"
    assert engine.merge_class("public", "phi") == "phi" and engine.merge_class("npi", "internal") == "npi"


def test_parse_answer():
    assert engine.parse_answer("initiative=claims; class=phi; blast=high") == {"initiative": "claims", "cls": "phi", "blast": "high"}
    assert engine.parse_answer("claims phi") is None


def test_held_out_has_no_extra_phi_misses():
    ev = engine.evalset()["held_out"]
    assert ev["per_class"]["phi"] == "4/4"


def test_board_guards():
    assert all(g["ok"] for g in draft.guard_cases(engine.plan()))
    p = engine.plan()
    assert not draft.verify_board("We are fully compliant.", p)[0]
