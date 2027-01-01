from stillcounts import build, check, count


def test_each_practice_change_runs_again_with_the_same_answer(built, tmp_path):
    again = tmp_path / "again"
    build.build(again)
    first, second = count.count(built), count.count(again)
    assert first == second
    for name in ("today", "tested", "comment", "number"):
        assert check.step(built, name)["points"] == check.step(again, name)["points"]
