# CI failure repair agent

When hundreds of engineers and their coding agents push all day, a red build is the most common interruption.
Most of the time goes into working out whose problem it is. This agent answers that from evidence, repairs the
real regressions in a sandbox, and asks a person before anything merges.

Live: https://ci-failure-repair-agent.demo.tanglement.ai (invented app and repositories, no sign-in)

## Try it (about 3 minutes)

1. Leave **Backend: sleep efficiency tests red** selected and press **Triage and repair**. Read the evidence: it
   fails on this commit and passes on main. Approve the fix.
2. Pick **Backend: research export privacy test red**. The change leaks personal fields. This path is marked
   sensitive, so two different people must approve.
3. Press a **Planted fix** button. A fix that only satisfies the visible test is blocked by tests the agent never saw.
4. Pick the two **Mobile** jobs and the last **Web** job. Flaky test, full disk, already broken on main: no code
   is changed in any of them.
5. Read the evaluation table, the pipeline health counts and the evidence log.

## Why it is built this way

- **Triage before repair.** A model asked to "make CI green" will happily edit code that was never wrong.
- **Code decides, the model proposes.** The cause comes from retries and sandbox runs. A fix must pass fixed
  checks, including hidden tests. The model cannot edit tests or approve anything.
- **Checkpoints follow risk.** Ordinary code needs one reviewer. Anything touching member data needs two.
- **Every claim has evidence.** Each verdict points to what was run, and the log is hash-chained.
- **Honest labels.** The page names who wrote each fix: a hosted model, a small fallback model, or the prepared
  repair used when no model answers or its fix is rejected.

## Technical details

Python 3.11, FastAPI, one static page.

| File | Does |
| --- | --- |
| `src/cirepair/triage.py` | Sorts a failure into regression, flaky, infrastructure, already broken or unknown |
| `src/cirepair/sandbox.py` | Runs code behind a syntax allowlist, in a separate process with CPU, memory and time limits |
| `src/cirepair/gate.py` | The checks a proposed fix must pass |
| `src/cirepair/ledger.py` | Approvals, hash-chained evidence log, health counts |
| `src/cirepair/evaluate.py` | Labelled triage and gate cases |

Limits: the jobs, logs and retry history are invented, merging is simulated, and the sandbox is a restricted
subprocess rather than a VM. The evaluation cases were written alongside the rules, so they catch regressions and
say nothing about unseen failures.

```
pip install -e ".[dev]"
pytest -q && ruff check .
uvicorn cirepair.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to let a model write the fixes.
