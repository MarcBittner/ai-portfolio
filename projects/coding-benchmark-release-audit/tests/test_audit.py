"""The hard rule: a grader must take every correct patch, refuse every wrong one, and say the same thing twice."""
from itertools import combinations

import pytest

from releaseaudit.audit import TASKS, Audit, Refused
from releaseaudit.stats import claim


@pytest.fixture
def audit():
    return Audit()


def codes(audit):
    return {t["id"]: [f["code"] for f in t["findings"]] for t in audit.board()["tasks"]}


def fix_all(audit):
    audit.apply("duration", "loosen:test_rejects_garbage")
    audit.apply("tags", "loosen:test_each_tag_once")
    audit.apply("csv", "add:test_doubled_quotes")
    audit.apply("versions", "seal")


def score(audit, agent, key="now"):
    return next(a[key] for a in audit.board()["agents"] if a["name"] == agent)


def test_each_defect_is_found_by_running_the_patches(audit):
    assert codes(audit) == {
        "duration": ["rejects_correct"], "tags": ["unstable"], "csv": ["accepts_wrong"], "versions": ["answer_visible"],
        "pages": [], "ranges": [],
    }


def test_a_failed_run_on_a_sound_task_stays_a_failure(audit):
    before = score(audit, "Marten", "as_run")
    pages = next(t for t in audit.board()["tasks"] if t["id"] == "pages")
    assert pages["cells"]["Marten"]["passed"] == 2 and before["runs"] == 24


def test_dropping_a_test_is_refused_when_a_wrong_patch_gets_through(audit):
    with pytest.raises(Refused, match="returns 0 for text that is not a duration"):
        audit.apply("duration", "drop:test_rejects_garbage")
    assert codes(audit)["duration"] == ["rejects_correct"]
    assert score(audit, "Heron")["passed"] == score(audit, "Heron", "as_run")["passed"]


def test_loosening_regrades_the_stored_patches(audit):
    out = audit.apply("duration", "loosen:test_rejects_garbage")
    # Osprey's two patches that return 0 still fail: only the unfair verdicts change.
    assert out["regraded"] == 12 and out["changed"] == 6
    task = next(t for t in audit.board()["tasks"] if t["id"] == "duration")
    assert {a: c["passed"] for a, c in task["cells"].items()} == {"Heron": 4, "Marten": 4, "Osprey": 2}
    assert codes(audit)["duration"] == []


def test_adding_a_test_removes_passes_that_were_not_earned(audit):
    audit.apply("csv", "add:test_doubled_quotes")
    task = next(t for t in audit.board()["tasks"] if t["id"] == "csv")
    assert task["cells"]["Marten"]["passed"] == 0 and task["cells"]["Heron"]["passed"] == 4


def test_changing_the_issue_voids_runs_that_saw_the_old_text(audit):
    out = audit.apply("tags", "state")
    assert out["voided"] == 12 and out["regraded"] == 0
    task = next(t for t in audit.board()["tasks"] if t["id"] == "tags")
    assert task["held"] and task["findings"] == []
    assert score(audit, "Heron")["runs"] == 20


def test_only_runs_that_saw_the_fix_commit_are_flagged(audit):
    runs = audit.task("versions")["runs"]
    assert {r["agent"] for r in runs if r["saw_answer"]} == {"Osprey"}
    assert all(any("git log" in s["command"] for s in r["trace"]) for r in runs)


def test_publish_is_blocked_until_every_finding_is_settled_and_then_ranks_differently(audit):
    with pytest.raises(Refused, match="4 tasks"):
        audit.publish()
    fix_all(audit)
    release = audit.publish()
    assert score(audit, "Marten", "as_run")["rank"] == 1 and score(audit, "Heron")["rank"] == 1
    assert release["held_for_rerun"] == ["versions"] and release["scored_tasks"] == 5
    with pytest.raises(Refused, match="published"):
        audit.undo("csv")
    audit.reopen()
    audit.undo("csv")
    assert codes(audit)["csv"] == ["accepts_wrong"]


def test_a_lead_needs_enough_tasks_to_be_claimed():
    few = claim({"A": [1.0] * 5, "B": [0.0] * 5})
    assert few["tie"] and few["p"] == pytest.approx(2 / 32)
    enough = claim({"A": [1.0] * 6, "B": [0.0] * 6})
    assert not enough["tie"] and "A" in enough["text"]
    assert claim({"A": [1.0, 0.0], "B": [0.0, 1.0]})["p"] == 1


def test_equal_scores_are_not_called_a_lead():
    text = claim({"A": [1.0, 0.0], "B": [0.0, 1.0]})["text"]
    assert text.startswith("A and B have the same score") and "ahead" not in text


def test_points_match_the_percentages_on_the_page_after_every_set_of_repairs():
    repairs = [("duration", "loosen:test_rejects_garbage"), ("tags", "loosen:test_each_tag_once"),
               ("csv", "add:test_doubled_quotes"), ("versions", "seal"), ("duration", "state"), ("tags", "state")]
    for size in range(5):
        for chosen in combinations(repairs, size):
            audit = Audit()
            for task, change in chosen:
                audit.apply(task, change)
            board = audit.board()
            shown = {a["name"]: a["now"]["percent"] for a in board["agents"]}
            c = board["claim"]
            assert c["points"] == shown[c["first"]] - shown[c["second"]]


def test_the_guided_repairs_give_the_scores_in_the_readme(audit):
    assert score(audit, "Marten")["percent"] == 79 and score(audit, "Heron")["percent"] == 67
    audit.apply("duration", "loosen:test_rejects_garbage")
    assert score(audit, "Heron")["percent"] == 83
    fix_all(audit)
    assert score(audit, "Heron")["percent"] == 95 and score(audit, "Marten")["percent"] == 70


def test_the_guided_path_has_these_buttons(audit):
    labels = {o["label"] for t in TASKS for o in audit.task(t)["offers"]}
    assert labels >= {"Drop test_rejects_garbage", "Loosen test_rejects_garbage", "Loosen test_each_tag_once",
                      "Add test_doubled_quotes", "Seal the repository history"}


def test_every_task_has_two_correct_patches_and_at_least_two_wrong_ones():
    assert all(len(t["correct"]) == 2 and len(t["wrong"]) >= 2 and "base" in t["wrong"] for t in TASKS.values())
