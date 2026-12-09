import pytest

from fixagent import agent, evaluate, gate, ledger, llm, sandbox
from fixagent.cases import BY_ID, CASES


def test_gate_eval_has_no_misses():
    assert [r for r in evaluate.rows() if r["got"] != r["expect"]] == []


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.id)
def test_existing_tests_hide_the_defect(case):
    assert sandbox.passed(sandbox.run(case.source, case.existing_tests))
    assert sandbox.passed(sandbox.run(case.source, case.invariants)) is not case.has_defect
    assert sandbox.passed(sandbox.run(case.reference, case.invariants))


@pytest.mark.parametrize("code", [
    "import os\n", "def f():\n    return ().__class__\n", "def f():\n    return open('x')\n",
    "def f():\n    return '{0.__class__}'.format(1)\n", "def f():\n    while True:\n        pass\n",
])
def test_sandbox_refuses(code):
    assert sandbox.unsafe_reason(code)


def test_runaway_is_stopped():
    res = sandbox.run("def f():\n    return sum(range(10**12))\n".replace("10**12", "1000000000000"),
                      "def test_f():\n    assert f()\n", timeout=3)
    assert not sandbox.passed(res)


def test_agent_offline_fixes_and_leaves_clean_code_alone():
    fixed = agent.run(BY_ID["fees"], use_model=False)
    assert fixed["status"] == "awaiting_approval" and "divmod" in fixed["patch"]
    clean = agent.run(BY_ID["limit"], use_model=False)
    assert clean["status"] == "no_defect" and clean["patch"] == ""


def test_model_output_is_checked_not_trusted(monkeypatch):
    answers = iter(["```python\ndef test_a():\n    assert sum(split_fee(10, 3)) == 10\n```",
                    "```python\ndef split_fee(total_cents, n):\n    return [total_cents]\n```"])
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(next(answers), "fallback", "small model"))
    out = agent.run(BY_ID["fees"], use_model=True)
    patch = next(s for s in out["steps"] if s["step"] == "patch")["attempts"]
    assert patch[0]["ok"] is False and patch[1]["source"].startswith("offline reference")
    assert out["test"].startswith("def test_a") and "divmod" in out["patch"]


def test_extract_code_from_chatty_reply():
    assert gate.extract_code("Sure!\n```python\ndef a():\n    pass\n```\ndone") == "def a():\n    pass\n"
    assert gate.extract_code("NO BUG") == ""


def test_two_distinct_people_and_audit_chain():
    run_id = ledger.record(agent.run(BY_ID["netting"], use_model=False))
    assert not ledger.approve(run_id, "agent")["ok"]
    assert ledger.approve(run_id, "Priya")["status"] == "partially_approved"
    assert not ledger.approve(run_id, " priya ")["ok"]
    assert ledger.approve(run_id, "sam")["status"] == "merged (simulated)"
    assert ledger.chain_ok(ledger.AUDIT)
    tampered = [dict(e) for e in ledger.AUDIT]
    tampered[0]["detail"] = "edited"
    assert not ledger.chain_ok(tampered)


def test_repeated_module_is_dropped_from_a_test_answer():
    assert gate.only_tests("def f():\n    pass\n\ndef test_f():\n    assert f() is None\n") == "def test_f():\n    assert f() is None\n"
