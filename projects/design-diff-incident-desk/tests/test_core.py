import copy

import pytest

from ddi_desk import codereview, design, incident


def test_sound_design_ships_with_conditions():
    r = design.review(design.SAMPLES["sound"]["facts"])
    assert r["verdict"] == "SHIP WITH CONDITIONS"
    assert [f["id"] for f in r["findings"]] == ["rollback"]


def test_storm_design_held_for_idempotency():
    r = design.review(design.SAMPLES["storm"]["facts"])
    assert r["verdict"] == "HOLD"
    assert {"idem", "timeout", "backoff"} <= {f["id"] for f in r["findings"]}


@pytest.mark.parametrize("check", design.CHECKS, ids=lambda c: c.id)
def test_every_check_fires_on_its_own_mutation(check):
    facts = copy.deepcopy(design.SAMPLES["sound"]["facts"])
    facts["rollback_tested"] = True
    assert design.review(facts)["verdict"] == "SHIP"
    facts[check.fact] = None
    assert check.id in {f["id"] for f in design.review(facts)["findings"]}


def test_three_high_findings_hold():
    facts = copy.deepcopy(design.SAMPLES["sound"]["facts"])
    facts["rollback_tested"] = True
    facts.update(call_timeout_ms=0, retry="none", dead_letter_queue=False)
    assert design.review(facts)["verdict"] == "HOLD"


def rules(name):
    return {c["rule"] for c in codereview.review(codereview.SAMPLES[name]["diff"])}


def test_charge_diff_flags_retry_timeout_and_tests():
    assert rules("charge") == {"retry-no-key", "no-timeout", "no-test"}


def test_report_diff_flags_loop_query_secret_swallow():
    assert {"n-plus-1", "secret", "swallow"} <= rules("report")


def test_clean_diff_has_no_comments():
    assert codereview.review(codereview.SAMPLES["clean"]["diff"]) == []


def test_comment_line_numbers_point_at_the_line():
    c = next(c for c in codereview.review(codereview.SAMPLES["charge"]["diff"]) if c["rule"] == "no-timeout")
    assert "requests.post" in codereview.SAMPLES["charge"]["diff"][c["line"] - 1][1]


@pytest.mark.parametrize("name,cause", [("storm", "retry-storm"), ("pool", "pool-exhausted"), ("config", "bad-config")])
def test_incident_root_cause(name, cause):
    r = incident.analyse(incident.SAMPLES[name]["log"])
    assert r["cause_id"] == cause
    assert "deploy" in r["suspect_change"]["src"]


def test_unparsable_log_is_reported():
    assert "error" in incident.analyse("hello")


def test_unknown_pattern_says_so():
    r = incident.analyse("10:00:00 WARN api odd thing")
    assert r["cause_id"] is None and r["confidence"] == "none"
