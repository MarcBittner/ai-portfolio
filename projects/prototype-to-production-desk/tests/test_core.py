from p2p_desk import catalog, llm, plan


def test_prototype_status():
    c = {p["id"]: p for p in catalog.prototype_cards()}
    assert c["P1"]["status"] == "ready" and c["P4"]["status"] == "ready"
    assert c["P3"]["status"] == "not ready" and "no named service owner" in c["P3"]["missing"]
    assert c["P2"]["status"] == "not ready"
    assert c["P7"]["status"] == "conditional" and len(c["P7"]["data_blockers"]) == 2


def test_dataset_certification():
    d = {x["id"]: x for x in catalog.dataset_cards()}
    assert d["D1"]["certified"] and d["D6"]["certified"]
    assert any("steward" in g for g in d["D4"]["gaps"])
    assert any("define" in g for g in d["D3"]["gaps"])
    assert any("complete" in g for g in d["D5"]["gaps"])


def test_proposed_plan_fits():
    ev = plan.evaluate(plan.PROPOSED)
    assert ev["ok"] and ev["hours_saved_week"] == 90 and ev["support_hours_week"] == 9


def test_ask_is_blocked_by_data_and_capacity():
    ev = plan.evaluate(plan.ASK_ALL_HIGH_VALUE)
    assert not ev["ok"] and ev["blocked"][0]["id"] == "P7" and not ev["within_capacity"]
    assert "cannot go ahead" in plan.rules_note(ev)


def test_note_check_rejects_invented_number_and_id():
    ev = plan.evaluate(plan.PROPOSED)
    assert llm.check_note(plan.rules_note(ev), ev, set(catalog.PR_BY_ID)) == []
    assert llm.check_note("Saves 999 hours on P9.", ev, set(catalog.PR_BY_ID))
