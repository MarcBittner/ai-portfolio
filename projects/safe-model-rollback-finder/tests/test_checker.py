"""The hard rule: which earlier version can safely go back in. One test per trap in TRAPS.md."""

import inspect

import pytest

from modelback import checker, features, world


def result(reg, night, way, version):
    return checker.check(reg, night, way, version)


@pytest.mark.parametrize(
    "way,chosen,passed_over",
    [("model", 9, [12, 11, 10]), ("model_code", 8, [12, 11, 10, 9]), ("model_code_image", 7, [12, 11, 10, 9, 8])],
)
def test_first_night_answer_moves_with_what_goes_back(reg, way, chosen, passed_over):
    found = checker.find(reg, "n1", way)
    assert found["chosen"] == chosen
    assert [c["version"] for c in found["looked"] if not c["passed"]] == passed_over


def test_unit_change_loads_but_gives_other_risks(reg):
    case = result(reg, "n1", "model_code", 12)
    assert case["stop"] == "replay"
    assert case["loads"] is True
    assert case["mismatches"] > 0
    assert case["hospitals"] == ["B", "C"]  # right for one of three hospitals only
    assert "mg/dL" in case["reason"]


def test_missing_value_sent_as_zero(reg):
    case = result(reg, "n1", "model_code", 9)
    assert case["stop"] == "replay" and "albumin" in case["reason"]


def test_column_order_breaks_code_that_reads_by_position():
    source = world.discharges(200)
    image = world.image_built("2025-01-01", "x")
    before = features.build("fc1", world.feed(source, frozenset()), image)
    after = features.build("fc1", world.feed(source, frozenset({"column_order"})), image)
    assert (before.creatinine != after.creatinine).all()


def test_swapped_discharge_codes_in_an_old_image(reg):
    case = result(reg, "n1", "model_code_image", 12)
    assert case["stop"] == "replay" and "discharge" in case["reason"]


def test_shifted_age_groups_in_todays_feature_code(reg):
    case = result(reg, "n1", "model", 10)
    assert case["stop"] == "replay" and "age" in case["reason"]


def test_mlflow_refuses_when_an_input_is_gone(reg):
    case = result(reg, "n1", "model", 12)
    assert case["stop"] == "loads" and case["loads"] is False


def test_library_warning_is_recorded_and_does_not_decide(reg):
    case = result(reg, "n1", "model_code", 8)
    assert case["passed"]
    assert any(c["result"] == "note" and "1.5.2" in c["detail"] for c in case["checks"])


def test_renamed_and_mapped_input_is_allowed(reg):
    assert "stay_renamed" in world.changes_on(world.NIGHTS["n1"]["date"])
    assert result(reg, "n1", "model_code", 8)["passed"]


def test_image_removed_by_the_keep_ten_rule(reg):
    case = result(reg, "n4", "model_code_image", 5)
    assert case["stop"] == "image"
    assert result(reg, "n4", "model_code", 5)["stop"] != "image"


def test_keep_count_comes_from_the_terraform_file(tmp_path):
    assert checker.keep_count() == 10
    other = tmp_path / "serving.tf"
    other.write_text(checker.TERRAFORM.read_text().replace("countNumber = 10", "countNumber = 3"))
    assert checker.keep_count(other) == 3
    assert len(checker.images_left("2026-06-10", other)) == 3


@pytest.mark.parametrize("version", [9, 10])
def test_changed_file_is_stopped_by_its_fingerprint(reg, version):
    assert result(reg, "n3", "model_code", version)["stop"] == "fingerprint"


def test_expired_approval(reg):
    assert result(reg, "n3", "model", 8)["stop"] == "approval"


def test_marked_bad_in_an_earlier_incident(reg):
    assert result(reg, "n1", "model", 11)["stop"] == "incident"


@pytest.mark.parametrize("way", list(world.WAYS))
def test_no_version_fits_and_none_is_offered(reg, way):
    found = checker.find(reg, "n5", way)
    assert found["chosen"] is None
    assert len(found["looked"]) == 12


def test_rare_lab_value_is_missed_by_the_small_set(reg, workdir):
    from modelback import truth

    records, _ = reg.stored(7)
    assert not (records.bnp > 5000).any()  # the small set holds no such result
    assert result(reg, "n3", "model_code", 7)["passed"]
    assert truth.wrong(workdir, "n3", "model_code", 7) > 0


def test_checker_never_sees_the_truth():
    text = inspect.getsource(checker)
    assert "import truth" not in text and '"truth"' not in text and "/ truth" not in text


def test_record_names_who_approved_and_fingerprints(reg):
    case = result(reg, "n1", "model", 9)
    assert case["approved_by"] == world.APPROVER and case["approved_on"] == "2025-10-21"
    assert all(c["fingerprint"].startswith("sha256:") for c in case["checks"] if c["result"] != "skipped")
