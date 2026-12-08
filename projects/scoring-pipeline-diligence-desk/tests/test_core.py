import pytest

from sdesk import advisor, checks, data, evalrun, pipeline, review, risk


def test_clean_feed_has_no_findings():
    assert checks.detect(data.clean_reference()) == []
    assert pipeline.run_fragile(data.clean_reference())["ok"]


def test_generator_is_deterministic_and_validates():
    assert data.generate({"duplicates"}) == data.generate({"duplicates"})
    with pytest.raises(ValueError):
        data.generate({"nope"})


@pytest.mark.parametrize("d", data.DEFECTS)
def test_each_defect_detected_alone(d):
    found = {f["class"] for f in checks.detect(data.generate({d}))}
    assert d in found
    assert found - {d, "crash"} == set()


def test_fragile_crashes_with_named_signature():
    rows = data.generate({"zero_followers"})
    out = pipeline.run_fragile(rows)
    assert not out["ok"] and "ZeroDivisionError" in out["error"]
    cl = checks.crash_clusters(rows)
    assert cl[0]["creators"] == ["creator-13"] and "ZeroDivisionError" in cl[0]["signature"]


def test_hardened_survives_everything_and_stays_close():
    rows = data.generate(set(data.DEFECTS))
    h = pipeline.run_hardened(rows)
    ref = pipeline.run_hardened(data.clean_reference())
    assert h["ok"] and h["fixed"]["duplicates_dropped"] == 15 and h["fixed"]["invalid_quarantined"] == 4
    assert {"creator-04", "creator-10"} <= set(h["skipped"])
    assert pipeline.spearman(h["scores"], ref["scores"]) >= 0.85


def test_unit_drift_is_corrected():
    h = pipeline.run_hardened(data.generate({"unit_drift"}))
    assert h["fixed"]["units_corrected"] > 0


def test_properties_fragile_fail_hardened_pass():
    rows = data.generate({"duplicates", "late_arrival"})
    bad = {p["name"]: p["ok"] for p in checks.properties(pipeline.run_fragile, rows)}
    good = checks.properties(pipeline.run_hardened, rows)
    assert not bad["re-delivering rows does not change scores"]
    assert all(p["ok"] for p in good)


def test_spearman_bounds():
    a = {"a": 1.0, "b": 2.0, "c": 3.0}
    assert pipeline.spearman(a, a) == 1.0
    assert pipeline.spearman(a, {"a": 3.0, "b": 2.0, "c": 1.0}) == -1.0
    assert pipeline.spearman({"a": 1.0}, {"a": 1.0}) is None


def test_risk_ranking_is_deterministic_and_ids_sequential():
    reg = review.review(set(data.DEFECTS))["register"]
    assert [r["id"] for r in reg] == [f"F-{i}" for i in range(1, len(reg) + 1)]
    assert [r["risk"] for r in reg] == sorted((r["risk"] for r in reg), reverse=True)
    assert risk.phase(20).startswith("Weeks 1-2") and risk.phase(10).startswith("By day 30") and risk.phase(3).startswith("By day 90")
    assert risk.likelihood(1, 24) == 1 and risk.likelihood(12, 24) == 5


def test_brief_validator_rejects_invented_ids_and_numbers():
    f = advisor.facts(review.review(set(data.DEFECTS)))
    assert advisor.problems(advisor.template(f), f) == []
    assert advisor.problems("F-99 is the biggest risk", f) == ["F-99"]
    assert "777" in advisor.problems("F-1 affects 777 creators", f)


def test_stored_eval_matches_fresh_run():
    fresh = evalrun.evaluate()
    assert fresh == evalrun.stored() and fresh["passes_gate"]
