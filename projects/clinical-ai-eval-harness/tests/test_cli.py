from clinical_eval.cli import main


def test_cli_baseline_exits_zero(capsys):
    assert main([]) == 0
    assert "PASS" in capsys.readouterr().out


def test_cli_regression_exits_nonzero_and_names_slice(capsys):
    assert main(["--candidate", "v3-audio-light"]) == 1
    out = capsys.readouterr().out
    assert "BLOCKED on audio" in out


def test_cli_uncalibrated_grader_exits_two(capsys):
    assert main(["--judge", "naive-judge"]) == 2
    assert "BLOCKED" in capsys.readouterr().err


def test_cli_keep_cues_flips_leaky_candidate(capsys):
    assert main(["--candidate", "v4-key-reader", "--keep-cues"]) == 0
    assert main(["--candidate", "v4-key-reader"]) == 1
