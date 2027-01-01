import pytest

from ideaboard import rules

BASE = {"work": "lookup", "data": "business", "reader": "staff", "action": "suggests", "vendor": "inside",
        "frequency": "daily", "source": "handbook"}

# One case for every row of the table: the change to BASE that must make the row apply.
CASES = {
    "stop_vendor": {"data": "phi", "vendor": "uncovered"},
    "unwritten": {"work": "unwritten"},
    "no_source": {"source": "none"},
    "fixed": {"work": "fixed"},
    "lookup": {},
    "depends": {"work": "depends"},
    "class_phi": {"data": "phi"},
    "class_deid": {"data": "deid"},
    "class_staff": {"data": "staff"},
    "class_business": {},
    "class_public": {"data": "public"},
    "review_architecture": {},
    "review_code": {"work": "fixed"},
    "review_privacy": {"data": "staff"},
    "review_deid": {"data": "deid"},
    "review_vendor": {"vendor": "covered"},
    "review_baa": {"data": "phi", "vendor": "covered"},
    "review_member": {"reader": "member"},
    "review_autonomy": {"action": "acts"},
    "ready_rule_tests": {"work": "fixed"},
    "ready_alerts": {"work": "fixed"},
    "ready_manual": {"work": "fixed"},
    "ready_eval_questions": {},
    "ready_source_monitor": {},
    "ready_source_owner": {},
    "ready_search_off": {},
    "ready_eval_cases": {"work": "depends"},
    "ready_step_log": {"work": "depends"},
    "ready_step_limit": {"work": "depends"},
    "ready_undo": {"work": "depends"},
    "ready_person_decides": {},
    "ready_approve_member": {"reader": "member"},
    "ready_stop_undo": {"action": "acts"},
    "ready_access_log": {"data": "phi"},
}


def test_every_row_has_a_case():
    assert {r.key for r in rules.RULES} == set(CASES)
    assert len(rules.RULES) == len(CASES)


@pytest.mark.parametrize("key", CASES)
def test_row_applies(key):
    assert key in rules.decide(BASE | CASES[key])["applied"]


@pytest.mark.parametrize("change,pattern", [
    ({"work": "fixed"}, "plain"), ({}, "search"), ({"work": "depends"}, "agent"), ({"work": "unwritten"}, "not_now"),
])
def test_pattern(change, pattern):
    assert rules.decide(BASE | change)["pattern"] == pattern


def test_agent_says_why_simpler_was_not_enough():
    why = rules.decide(BASE | {"work": "depends"})["simpler"]
    assert "Plain code" in why and "Search" in why


@pytest.mark.parametrize("work", ["fixed", "lookup", "depends", "unwritten"])
def test_patient_data_to_uncovered_vendor_is_stopped_whatever_the_work(work):
    d = rules.decide(BASE | {"work": work, "data": "phi", "vendor": "uncovered"})
    assert d["pattern"] == "not_now" and d["reviews"] == [] and d["readiness"] == []
    assert d["stopped"]["reason"] == "Patient data to a vendor without a business associate agreement"
    assert len(d["stopped"]["allowed"]) == 3


@pytest.mark.parametrize("fix", [{"vendor": "covered"}, {"vendor": "inside"}, {"data": "deid"}])
def test_each_allowed_way_lifts_the_stop(fix):
    d = rules.decide(BASE | {"data": "phi", "vendor": "uncovered"} | fix)
    assert d["stopped"] is None and d["pattern"] == "search" and d["reviews"]


def test_same_form_same_answer():
    assert rules.decide(BASE) == rules.decide(dict(BASE))
