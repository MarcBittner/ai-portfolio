# Agent crash and acceptance gate

An agent pays supplier invoices. Kill its worker at any step, resume it, and see whether the written
acceptance criteria still hold. A release gate runs every case with every crash.

The company, suppliers, invoices and bank are made up. No model is called: a scripted planner stands in for one.

**Live demo: [agent-crash-acceptance-gate.demo.tanglement.ai](https://agent-crash-acceptance-gate.demo.tanglement.ai)**

## Try it

1. Leave the defaults and press **Run**, then **Resume the run**: one payment.
2. Switch off the idempotency key and asking the bank, run and resume again: two payments.
3. Press **Run the acceptance suite**: the release is blocked, and each failure can be replayed.
4. Pick the large invoice: the run waits, a clerk is refused, a manager releases it.

## How it works

- `core.py` holds a seven-step state graph with a conditional approval interrupt, a checkpoint after each
  step, six protections that can be switched off, and seven acceptance criteria checked on the end state.
- The suite is 90 runs: each request, undisturbed and with the worker killed before and after each step.
- Limits: one workflow, one worker death per run, a simulated bank, state held for one request only.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn crashgate.api:app --app-dir src --port 8080
```
