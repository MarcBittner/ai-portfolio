from rationalization_desk import catalog, llm, plan


def test_scorecard_flags_targets():
    c = {p["id"]: p for p in catalog.scorecards()}
    assert c["CRM-A"]["meets_targets"]
    assert any("availability" in b for b in c["CRM-B"]["breaches"])
    assert any("support ends" in b for b in c["MW-OLD"]["breaches"])
    assert any("change failure" in b for b in c["WEB-A"]["breaches"])


def test_ai_policy_two_approvers_when_unhealthy():
    pol = {p["id"]: catalog.ai_change_policy(p) for p in catalog.PLATFORMS}
    assert pol["CRM-A"]["approvers"] == 1 and not pol["CRM-A"]["freeze"]
    assert pol["WEB-A"]["approvers"] == 2 and pol["WEB-A"]["freeze"]


def test_proposed_plan_fits():
    ev = plan.evaluate(plan.PROPOSED)
    assert ev["ok"] and ev["saving_k"] == 1300 and ev["links"] == 17 and ev["migration_k"] == 765
    assert ev["year1_net_k"] == ev["saving_k"] - ev["migration_k"]


def test_only_platform_in_group_is_blocked():
    ev = plan.evaluate(["ERP-1"])
    assert ev["blocked"] and not ev["ok"]
    assert "ERP-1" in plan.rules_note(ev)


def test_retiring_both_peers_is_blocked():
    assert plan.evaluate(["CRM-A", "CRM-B"])["blocked"]


def test_over_budget_flagged():
    ev = plan.evaluate(["CRM-A", "MW-OLD", "WEB-B"])
    assert not ev["within_budget"]


def test_check_note_rejects_invented_numbers():
    ev = plan.evaluate(["CRM-B"])
    ids = set(catalog.BY_ID)
    good = plan.rules_note(ev)
    assert llm.check_note(good, ev, ids) == []
    assert llm.check_note("Saves 9999k.", ev, ids)
    assert llm.check_note("Retire CRM-Z.", ev, ids)


def test_check_note_blocked_must_say_so():
    ev = plan.evaluate(["ERP-1"])
    assert llm.check_note("It saves 2400k.", ev, set(catalog.BY_ID))
