from feature_platform.engine import PROMPTS
from feature_platform.gate import main


def p(v):
    return str(PROMPTS / f"{v}.json")


def test_cli_exit_codes(capsys):
    assert main([p("v2")]) == 0
    assert main([p("v3")]) == 1
    out = capsys.readouterr().out
    assert "FAIL no theme regresses" in out and "PASS accuracy floor" in out


def test_cli_without_baseline_checks_floor_only():
    assert main([p("v1"), "--baseline", "none"]) == 1
    assert main([p("v2"), "--baseline", "none"]) == 0
