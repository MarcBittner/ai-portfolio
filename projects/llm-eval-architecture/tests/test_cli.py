from evalarch.cli import main


def test_baseline_exits_zero(capsys):
    assert main([]) == 0
    assert "gate vs prod-baseline: PASS" in capsys.readouterr().out


def test_regressed_candidate_exits_one_and_names_slices(capsys):
    assert main(["--candidate", "v2-fast-path"]) == 1
    assert "BLOCKED on summarization, triage" in capsys.readouterr().out


def test_uncalibrated_judge_exits_two(capsys):
    assert main(["--judge", "naive"]) == 2
    assert "REFUSED" in capsys.readouterr().err
