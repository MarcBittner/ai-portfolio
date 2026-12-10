# spec-coverage-journey-gate

![A change refused because the screen still allows the assignment](docs/screenshot.png)

When coding agents write the code, someone has to decide what ships. This demo takes a written task for a small driver-compliance app, lets an agent write the tests and then the code, and puts the result through a gate that no model can talk its way past.

**Live:** https://spec-coverage-journey-gate.demo.tanglement.ai (invented drivers and code, no sign-in)

## Try it (about three minutes)

1. Leave **expired medical certificate** selected and press **Run the agent**. You see each check, the three screens the change produces, and the tests and code behind them.
2. Press **Rule fixed, screen forgotten**. Unit tests pass and coverage is fine, but an expired driver can still be assigned a load. The user journey catches it.
3. Press **Only the happy path tested** and **Off by one on the last day**. Coverage catches the first, a boundary check the agent never saw catches the second.
4. Look at **Where to add tests first**: today's coverage measured per area, with the untested, risky code on top.
5. Press **Run the gate's own tests** to see every good and bad sample judged again.

## What the gate requires

| Check | What it stops |
| --- | --- |
| A new test fails on today's code | Tests written after the fact that prove nothing |
| All tests pass on the new code | Broken changes |
| Line coverage at least 90% | Branches nobody ran |
| The user journey passes | A correct rule that never reaches the screen |
| Hidden boundary checks | Code that satisfies only its own tests |

## Why it is built this way

- **The model writes, code decides.** The verdict is deterministic and tested.
- **Context lives in a file.** The agent gets [AGENTS.md](AGENTS.md) and the task spec, both plain markdown that a team can review.
- **Feedback, then one retry.** A refused attempt gets the reason back. Hidden checks stay hidden.
- **Honest labels.** The page says who wrote each change: a hosted model, a small fallback model, or the prepared answer.

## Limits

The app and tasks are invented and small. The journey step checks the screens the change renders; it does not drive a real browser, which in a real pipeline would be a Playwright job in the same place. Coverage is line coverage, not branch coverage. Generated code runs under a Python allowlist and resource limits, which is enough for a demo and not a substitute for a container per run.

## Technical details

Python 3.11, FastAPI, one static page, one container (256 MB).

- `tasks.py` task specs, today's code, good and bad changes
- `sandbox.py` AST allowlist, resource-limited subprocess, line coverage with `sys.settrace`
- `gate.py` the five checks, the journey and the coverage baseline
- `agent.py` prompt, two attempts, labelled fallback
- `evaluate.py` runs every sample through the gate; exits 1 on a wrong verdict

```bash
cd projects/spec-coverage-journey-gate
pip install -e ".[dev]"
PYTHONPATH=src uvicorn specgate.api:app --port 8080
PYTHONPATH=src python -m specgate.evaluate
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to let a model write the change. Without it the prepared answers run.
