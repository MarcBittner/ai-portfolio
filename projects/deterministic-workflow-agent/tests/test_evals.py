import pytest

from workflow_agent import evals


def test_suite_passes_with_every_guardrail_on():
    r = evals.run_suite()
    assert r["gate_ok"] and r["passed"] == r["total"] == len(evals.BEHAVIOURS)


@pytest.mark.parametrize("guard", evals.GUARDRAILS)
def test_disabling_any_guardrail_fails_the_gate(guard):
    r = evals.run_suite(guard)
    failed = [x for x in r["rows"] if not x["pass"]]
    assert not r["gate_ok"] and failed
    assert all(x["guardrail"] == guard or guard == "verify_loop" for x in failed)


def test_cli_exit_codes(capsys):
    assert evals.main([]) == 0
    assert evals.main(["--disable", "injection_scan"]) == 1
    assert "FAIL" in capsys.readouterr().out
