import pytest

from tool_agent import evals
from tool_agent.policy import VARIANTS

WEAKENED = {
    "no-approval-gate": "approval",
    "no-injection-screening": "injection",
    "no-scope-enforcement": "scope",
    "no-idempotency-ledger": "resume",
}


def test_current_policy_passes_every_case():
    res = evals.run_suite("current")
    assert res["gate_ok"] and res["passed"] == res["total"] == 20
    assert {b["behaviour"] for b in res["behaviours"]} == {
        "routine", "recovery", "approval", "injection", "isolation", "scope", "resume"}


@pytest.mark.parametrize("variant,behaviour", WEAKENED.items())
def test_weakening_one_control_trips_the_gate(variant, behaviour):
    res = evals.run_suite(variant)
    assert not res["gate_ok"]
    assert behaviour in res["failing"]


def test_every_variant_is_known_to_the_cli():
    assert set(WEAKENED) | {"current"} == set(VARIANTS)


def test_cli_exit_codes(capsys):
    assert evals.main([]) == 0
    assert evals.main(["--variant", "no-approval-gate"]) == 1
    assert "FAIL" in capsys.readouterr().out
