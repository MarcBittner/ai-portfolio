from trace_eval.cli import main


def test_exit_codes(capsys):
    assert main(["--candidate", "v2-fixed"]) == 0
    assert main(["--candidate", "v3-lite"]) == 1
    assert "BLOCKED" in capsys.readouterr().out
    assert main(["--judge", "length-judge"]) == 2
