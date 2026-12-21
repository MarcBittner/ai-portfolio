from change_desk import catalog, llm, plan


def card(i):
    return catalog.card(catalog.BY_ID[i])


def test_ready_and_blocked_statuses():
    assert [c["id"] for c in catalog.solution_cards() if c["status"] == "ready"] == ["S1", "S4"]
    assert card("S2")["status"] == "approvals pending"
    assert card("S5")["status"] == "not ready"


def test_privacy_only_required_for_personal_data():
    assert not any("Privacy" in m for m in card("S1")["missing"])
    assert any("Privacy" in m for m in catalog.card({**catalog.BY_ID["S1"], "personal_data": True})["missing"])


def test_ai_needs_eval_floor():
    assert any("evaluation score 0.87" in m for m in card("S3")["missing"])


def test_proposed_plan_fits():
    ev = plan.evaluate(plan.PROPOSED)
    assert ev["ok"] and ev["hours_saved_week"] == 100 and ev["support_hours_week"] == 9


def test_ask_is_blocked_and_over_slots():
    ev = plan.evaluate(plan.ASK_ALL)
    assert not ev["ok"] and ev["blocked"][0]["id"] == "S2" and not ev["within_slots"]
    assert "cannot go ahead" in plan.rules_note(ev)


def test_live_flags():
    flagged = {c["name"] for c in catalog.live_cards() if c["flags"]}
    assert flagged == {"Expense-report classifier"}


def test_note_check_rejects_invented_number_and_id():
    ev = plan.evaluate(plan.PROPOSED)
    assert llm.check_note(plan.rules_note(ev), ev, set(catalog.BY_ID)) == []
    assert llm.check_note("Saves 999 hours on S9.", ev, set(catalog.BY_ID))
