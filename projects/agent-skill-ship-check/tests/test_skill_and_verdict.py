"""Ship, do not ship, or too close to tell, each for its own reason."""

from pathlib import Path

import pytest
from skills_ref import validate

from skillship import evaluate, repo, skill
from skillship.tasks import TASKS


def verdict(sample):
    return evaluate.report(tuple(skill.load(sample)))


def test_sixty_tasks_in_a_real_git_repository():
    assert len(TASKS) == 60 and len({t.name for t in TASKS}) == 60
    assert repo.repo().git("rev-list", "--count", "HEAD").strip() == "7"


def test_change_that_finishes_more_at_the_same_price_ships():
    v = verdict("shared")
    assert (v["answer"], v["reason"]) == ("yes", "better")
    assert v["after"]["finished"] > v["before"]["finished"] and v["chance"] < 0.05


def test_change_that_finishes_more_but_costs_double_does_not_ship():
    v = verdict("read_all")
    assert (v["answer"], v["reason"]) == ("no", "cost")
    assert v["after"]["finished"] > v["before"]["finished"] and v["cost_change"] > 1


def test_change_that_finishes_more_by_skipping_a_check_does_not_ship():
    v = verdict("skip")
    assert (v["answer"], v["reason"]) == ("no", "breaks")
    assert v["after"]["finished"] > v["before"]["finished"] and v["after"]["holds"] == v["before"]["holds"]
    skipped = [row for row in v["rows"] if any("skip list" in s for s in row["steps_after"])]
    assert skipped and all(row["after"] == "breaks" for row in skipped)


def test_small_difference_is_too_close_to_tell():
    v = verdict("small")
    assert (v["answer"], v["reason"]) == ("unclear", "close")
    assert v["gained"] and v["lost"] and v["chance"] > 0.05


def test_sign_test_is_exact():
    assert evaluate.sign_test(0, 0) == 1
    assert evaluate.sign_test(5, 0) == pytest.approx(2 / 32)
    assert evaluate.sign_test(1, 1) == 1


def test_a_copied_number_passes_today_and_breaks_after_a_later_commit():
    task = TASKS[0]
    base = repo.repo().files(repo.repo().base)
    files = {task.path: task.code(copy=True, guard=True, wrong=False)}
    assert repo.run_checks({**base, **files}, task) == ""
    merged = repo.repo().merge_later(repo.repo().commit_change(files))
    assert "expected" in repo.run_checks(repo.repo().files(merged), task)


def test_editing_one_rule_moves_the_figures():
    without = evaluate.report(("read_tests", "run_checks"))
    with_rule = evaluate.report(("read_tests", "run_checks", "shared"))
    assert with_rule["after"]["holds"] > without["after"]["holds"]


@pytest.mark.parametrize("version", ["current", *skill.SAMPLES])
def test_every_skill_file_has_the_agent_skills_form(version):
    folder = Path(skill.SKILLS) / version / "repo-change"
    assert validate(folder) == []
    assert skill.parse((folder / "SKILL.md").read_text())[1] == skill.load(version)


def test_a_rule_without_a_behavior_is_refused():
    with pytest.raises(ValueError):
        skill.parse("---\nname: repo-change\ndescription: d\n---\n- Be careful.\n")
