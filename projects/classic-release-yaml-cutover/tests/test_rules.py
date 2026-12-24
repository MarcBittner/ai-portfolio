import pytest
import yaml

from releasecutover import convert, rehearse, sample

CHECKS = convert.environment_checks(sample.RELEASE)


def run(yaml_text, checks=None):
    return {r["id"]: r for r in rehearse.rehearse(sample.RELEASE, yaml_text, checks or {})}


def differing(yaml_text, checks=None):
    return {i for i, r in run(yaml_text, checks).items() if not r["same"]}


def full():
    return convert.to_yaml(sample.RELEASE, controls=True)


def test_tasks_only_conversion_loses_every_control():
    text = convert.to_yaml(sample.RELEASE, controls=False)
    assert differing(text) == {"main", "feature", "self-approval", "alert", "late-approval", "queue", "secrets"}
    assert run(text)["main"]["new"]["Prod"] == "deploys"
    assert run(text)["main"]["classic"]["Prod"] == "waits for approval by Release Managers"


def test_neither_the_file_nor_the_environment_is_enough_alone():
    assert differing(full()) == {"main", "self-approval", "alert", "late-approval", "queue"}
    naive = convert.to_yaml(sample.RELEASE, controls=False)
    assert differing(naive, CHECKS) == {"feature", "queue", "secrets"}


def test_both_together_behave_like_the_classic_release():
    assert differing(full(), CHECKS) == set()


def test_a_mistyped_environment_name_is_an_environment_with_no_checks():
    typo = full().replace("environment: billing-prod", "environment: billing-production")
    rows = run(typo, CHECKS)
    assert rows["main"]["new"]["Prod"] == "deploys"
    assert {"main", "self-approval", "alert", "late-approval", "queue"} <= differing(typo, CHECKS)


def test_a_condition_without_succeeded_ships_after_a_failed_test_stage():
    text = full().replace("and(succeeded(), eq(variables['Build.SourceBranch'], 'refs/heads/main'))",
                          "eq(variables['Build.SourceBranch'], 'refs/heads/main')")
    assert "qa-fails" in differing(text, CHECKS)


def test_default_lock_behaviour_cancels_releases_the_classic_qa_stage_kept():
    text = full().replace("  lockBehavior: sequential\n", "")
    row = run(text, CHECKS)["queue"]
    assert not row["same"] and row["new"]["QA"] != row["classic"]["QA"]


def test_a_removed_step_is_noticed():
    doc = yaml.safe_load(full())
    doc["stages"][1]["jobs"][0]["strategy"]["runOnce"]["deploy"]["steps"].pop()
    text = yaml.safe_dump(doc, sort_keys=False)
    assert differing(text, CHECKS) == {"tasks"}


@pytest.mark.parametrize("text", [
    "", "stages: [", "just words", "stages:\n- template: deploy.yml\n",
    "trigger: [main]\nstages:\n- stage: Dev\n  condition: eq(variables.x, 1)\n  jobs:\n  - job: a\n    steps: []\n",
    "stages:\n- stage: Dev\n  dependsOn: Nowhere\n  jobs:\n  - job: a\n    steps: []\n",
])
def test_what_cannot_be_read_is_never_passed(text):
    with pytest.raises(rehearse.Unreadable):
        rehearse.rehearse(sample.RELEASE, text, CHECKS)
