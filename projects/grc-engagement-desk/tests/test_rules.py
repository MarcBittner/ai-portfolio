from datetime import date

from engagementdesk import rules, sample
from engagementdesk.library import CONTROLS, FRAMEWORKS

TODAY = date(2030, 1, 1)


def clients():
    return {c["id"]: c for c in sample.build()}


def test_missing_failed_and_out_of_date_evidence_are_gaps():
    assert rules.gap("mfa", {"passed": None, "age_days": None}) == "missing"
    assert rules.gap("mfa", {"passed": False, "age_days": 0}) == "failed"
    assert rules.gap("mfa", {"passed": True, "age_days": 31}) == "out of date"
    assert rules.gap("mfa", {"passed": True, "age_days": 30}) is None


def test_each_client_is_tested_only_on_controls_its_frameworks_ask_for():
    for c in clients().values():
        for key in c["evidence"]:
            assert set(CONTROLS[key]["clauses"]) & set(c["frameworks"])
    assert all(set(c["clauses"]) <= set(FRAMEWORKS) for c in CONTROLS.values())


def test_an_analysts_queue_pushes_their_later_client():
    all_clients = list(clients().values())
    out = rules.forecast(all_clients, sample.ANALYSTS, TODAY)
    assert out["harbor"]["status"] == "will miss"
    assert out["cedar"]["status"] == "will miss"
    next(c for c in all_clients if c["id"] == "cedar")["analyst"] = "chen"
    moved = rules.forecast(all_clients, sample.ANALYSTS, TODAY)
    assert moved["cedar"]["slack_days"] > out["cedar"]["slack_days"]


def test_client_update_states_the_late_date_in_business_words():
    c = clients()["harbor"]
    out = rules.forecast([c], sample.ANALYSTS, TODAY)["harbor"]
    text = rules.client_update(c, out, "Dana")
    assert "will not be ready" in text and "open items" in text
