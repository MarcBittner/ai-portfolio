import pytest

from srd import evalrun, probes, questionnaire, review, risk


def test_clean_system_has_no_findings():
    for s in evalrun.SEEDS:
        assert probes.run(frozenset(), s) == {}
    assert review.review(set())["readiness"]["passing"] == review.review(set())["readiness"]["total"]


@pytest.mark.parametrize("d", probes.DEFECTS)
@pytest.mark.parametrize("seed", evalrun.SEEDS)
def test_each_defect_found_alone(d, seed):
    assert set(probes.run(frozenset({d}), seed)) == {d}


def test_tenant_probe_names_unguarded_endpoints():
    f = probes.run(frozenset({"tenant_leak"}), 7)["tenant_leak"]
    assert "export_csv" in f["detail"] and "share_link" in f["detail"] and f["count"] == 2


def test_backup_probe_finds_missing_table():
    assert "integrations" in probes.run(frozenset({"backup_untested"}), 7)["backup_untested"]["detail"]


def test_feed_strict_accepts_good_row():
    assert probes.run(frozenset(), 7).get("feed_unvalidated") is None


def test_forecast_honest_number_is_lower_when_leaky():
    f = probes.run(frozenset({"leaky_backtest"}), 7)["leaky_backtest"]
    assert f["reported"] > 0.5 and f["honest"] < 0


def test_register_is_ordered_and_ids_stable():
    rev = review.review(set(probes.DEFECTS))
    assert [r["id"] for r in rev["register"]] == [f"F-{i}" for i in range(1, 10)]
    risks = [r["risk"] for r in rev["register"]]
    assert risks == sorted(risks, reverse=True)
    assert rev["register"][0]["class"] in {"tenant_leak", "shared_admin", "backup_untested"}


def test_criteria_follow_findings():
    rev = review.review({"audit_gaps"})
    gap = {c["id"] for c in rev["criteria"] if c["status"] == "gap"}
    assert gap == set(risk.CONTROLS_OF["audit_gaps"])


def test_verdicts():
    rev = review.review({"shared_admin"})
    q1 = questionnaire.facts(["CC6.1", "CC6.2"], rev, "q")
    assert q1["verdict"] == "No"
    assert questionnaire.facts(["CC6.1", "CC6.7"], rev, "q")["verdict"] == "Partial"
    assert questionnaire.facts(["CC6.7"], rev, "q")["verdict"] == "Yes"


def test_validator_rejects_invented_things():
    rev = review.review({"audit_gaps"})
    f = questionnaire.facts(["CC7.2"], rev, "q")
    assert questionnaire.problems("No. CC7.2 has a gap (F-1): 4 of 10 actions are not logged.", f) == []
    assert questionnaire.problems("No. CC9.9 is a gap (F-1).", f)
    assert questionnaire.problems("No. 7 of 10 actions are not logged (F-1).", f)
    assert questionnaire.problems("Yes, CC7.2 is fully in place.", f)
    assert questionnaire.problems("No, but we hold SOC 2 Type II certification.", f)


def test_validator_flags_gap_language_on_yes():
    f = questionnaire.facts(["CC8.1"], review.review(set()), "q")
    assert f["verdict"] == "Yes"
    assert questionnaire.problems("Yes. CC8.1 is in place.", f) == []
    assert questionnaire.problems("Yes, although there is a gap.", f)


def test_keyword_match():
    assert "CC6.7" in questionnaire.match("Do you encrypt partner credentials?")
    assert questionnaire.match("What is your favourite colour?") == []


def test_stored_report_matches_fresh_run():
    assert evalrun.stored() == evalrun.evaluate()
