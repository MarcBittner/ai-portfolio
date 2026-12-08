import pytest

from codingevals import registry, service
from codingevals.catalog import CODES
from codingevals.clusters import clusters
from codingevals.data import base_cases, make_case
from codingevals.extract import extract, teeth_count, validate
from codingevals.gate import gate
from codingevals.judge import calibration, judge
from codingevals.metrics import evaluate


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    registry.reset()


def test_dataset_shape():
    cs = base_cases()
    assert 60 <= len(cs) <= 100
    assert {c["slice"] for c in cs} == {"diagnostic", "preventive-perio", "restorative", "endo-surgery"}
    assert len({c["id"] for c in cs}) == len(cs)
    for c in cs:
        for g in c["gold"]:
            assert g["code"] in CODES and 0 <= g["sentence_idx"] < len(c["sentences"])


def test_expert_gold_sentences_are_supported_by_the_judge():
    for c in base_cases():
        for g in c["gold"]:
            ok, why = judge(c["sentences"][g["sentence_idx"]], g["code"])
            assert ok, (c["id"], why)


def test_tooth_count():
    assert teeth_count("teeth #2 through #8") == 7
    assert teeth_count("teeth #19 and #20") == 2


def test_variant_choice_by_version():
    s = ["Scaling and root planing performed on the lower left quadrant, teeth #19 and #20."]
    assert extract(s, "v2")["codes"][0]["code"] == "D4341"
    assert extract(s, "v3")["codes"][0]["code"] == "D4342"
    assert extract(["Tooth #3 mesio-occlusal composite placed."], "v2")["codes"][0]["code"] == "D2392"
    assert extract(["Tooth #3 mesio-occlusal composite placed."], "v1")["codes"][0]["code"] == "D2391"


def test_declined_and_planned_wording():
    declined = ["Patient declined the four bitewing radiographs today."]
    assert extract(declined, "v2")["codes"] == [] and extract(declined, "v4")["codes"][0]["code"] == "D0274"
    planned = ["Full coverage crown recommended and patient will schedule."]
    assert extract(planned, "v2")["codes"][0]["code"] == "D2740" and extract(planned, "v3")["codes"] == []


def test_validator_holds_impossible_combinations():
    kept, held = validate([{"code": "D1110"}, {"code": "D4341"}, {"code": "D1206"}])
    assert [c["code"] for c in kept] == ["D1206"] and held[0]["codes"] == ["D1110", "D4341"]


def test_judge_calibration_is_enforced_and_not_perfect():
    cal = calibration()
    assert cal["ok"] and cal["agreement"] < 1.0 and cal["disagreements"]


def test_evaluation_is_deterministic_and_matches_stored_report():
    assert evaluate(base_cases(), "v2") == evaluate(base_cases(), "v2")
    assert service.stored_check()["matches"]


def test_v3_promotes_and_v4_is_blocked_with_slices_named():
    ok = service.run_gate("v3", "v2", include_added=False)
    assert ok["pass"] and not ok["failing_slices"]
    bad = service.run_gate("v4", "v2", include_added=False)
    assert not bad["pass"] and bad["failing_slices"] == ["diagnostic", "preventive-perio"]
    assert any(f.get("code") == "D0274" for f in bad["failures"])


def test_blended_f1_hides_the_regression():
    v2, v4 = evaluate(base_cases(), "v2"), evaluate(base_cases(), "v4")
    assert abs(v4["overall"]["f1"] - v2["overall"]["f1"]) < 0.01
    assert not gate(v4, v2)["pass"]


def test_rollback_to_v1_is_blocked():
    assert not service.run_gate("v1", "v2", include_added=False)["pass"]


def test_promote_changes_production_only_on_pass():
    assert service.promote("v4")["promoted"] is False and registry.production() == "v2"
    assert service.promote("v3")["promoted"] is True and registry.production() == "v3"


def test_clusters_name_the_causes():
    ids = {c["id"] for c in clusters(evaluate(base_cases(), "v2"))}
    assert {"planned-coded", "variant-srp", "variant-composite"} <= ids


def test_cluster_case_persists_and_joins_the_eval():
    rep = service.report("v2")
    case = service.add_cluster_case("v2", "planned-coded")
    assert not case["already"] and case["gold"]
    assert service.report("v2")["cases"] == rep["cases"] + 1
    assert service.add_cluster_case("v2", "planned-coded")["already"]
    assert any(c["id"] == case["id"] for c in registry.added_cases())


def test_make_case_is_stable():
    assert make_case("crown_planned", 100) == make_case("crown_planned", 100)
