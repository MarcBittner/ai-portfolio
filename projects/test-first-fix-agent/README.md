# Test-first fix agent

A coding agent for software where a wrong change moves money. It may propose a fix only after it has shown
the bug with a test that **fails** on today's code, and nothing lands until people approve it.

Live: https://test-first-fix-agent.demo.tanglement.ai

## Try it (about 3 minutes)

1. Leave **Settlement netting** selected and press **Run agent**. The existing test passes, yet the code lets
   one asset cancel another. The agent writes a failing test, fixes the function and verifies the fix.
2. Press **Approve**, then **Approve** again as the second person. Money paths need two different people.
3. Switch to **Custody withdrawal approval** and press the planted patches. Each is blocked, with the reason.
4. Switch to **Pre-trade exposure limit** and run it. There is no bug, so the agent changes nothing.
5. Read the tables: how the gate does on labelled good and bad candidates, what happened so far, and the audit log.

Every answer is labelled with where it came from. If the model's test or fix fails a check, the page shows
the rejected attempt and then uses a prepared reference answer, labelled as such.

## Why it is built this way

- **A passing test suite is not evidence.** Each sample bug survives its existing tests.
- **The model proposes, code decides.** Acceptance is a fixed list of checks the model cannot argue with.
- **Fixes are checked against tests the model never saw**, so a fix that only satisfies its own test is caught.
- **Doing nothing is a valid result.** A claimed bug without a failing test is dropped.
- **Impact is counted, not claimed.** The figures come from the runs on the page.

All modules and data are invented.

## Technical details

| Part | File | What it does |
|---|---|---|
| Workflow | `src/fixagent/agent.py` | LangGraph graph: scan, write test, write patch, hold for approval |
| Acceptance rules | `src/fixagent/gate.py` | Test must fail by assertion today and agree with the rule; patch keeps the signature and passes new, existing and held-out tests |
| Sandbox | `src/fixagent/sandbox.py` | AST allowlist, then a subprocess with CPU, memory and file-size limits, trimmed builtins, empty environment |
| Audit and approvals | `src/fixagent/ledger.py` | Hash-chained log, distinct approvers, the agent cannot approve |
| Gate evaluation | `src/fixagent/evaluate.py` | Labelled candidates per class; exits 1 on any miss |

```bash
pip install -e '.[dev]'
pytest -q
python -m fixagent.evaluate
uvicorn fixagent.api:app --port 8080 --app-dir src
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to use a model; without it every step uses the
reference answers.

Limits: the "written rule" check and the held-out tests use a reference implementation that exists only
because these are samples; in a real repository that role belongs to property tests and a reviewer. The
sandbox is sized for short model-written functions, not hostile native code. Visitors cannot submit code.
Runs and the audit log are held in memory and reset on restart. Merging is simulated.
