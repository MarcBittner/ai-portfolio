# rollout-reversibility-checker

![Rollout reversibility checker](docs/screenshot.png)

Before a rollout runs, someone has to say which steps can be taken back and which cannot. This page reads a ledger node rollout (sequencer, provers, settlement contract), labels each step **reversible** or **one-way**, and says **no-go** when the order is unsafe: a one-way step taken before anything was verified, one that nothing validates afterwards, or a step that runs before something it depends on. When it blocks a plan it shows an order that would pass, or names the check that is missing.

A language model can propose the labels and the call. Code recomputes them and throws out a proposal that gets any of it wrong.

**Live:** https://rollout-reversibility-checker.demo.tanglement.ai. The plans are made up and nothing is ever deployed.

## Try it in three minutes

1. **Format switch scheduled too early** is preloaded. Press **Run it**: no-go. Switching the block format cannot be undone, the provers cannot read it yet, and nothing has been verified. The safe order is printed underneath.
2. Pick **The same rollout, reordered**: go, with each one-way step marked so the engineer stops before it.
3. Pick **Cleanup that removes the way back**: the snapshot is about to be deleted before balances are validated.
4. Pick **Contract update with nothing after it**: no order fixes this one, so it asks for a validation step.
5. Pick **Timeouts and log level**: everything can be set back, so there is nothing to gate.
6. Press any of the **Bad proposals**. Each wrong answer is rejected with the reason.

## Why it is built this way

- "Can we roll back?" has to be answered per step, before the rollout, not during the incident.
- One irreversible step changes the whole plan after it: from there the only way out is a forward fix. So the one-way steps go as late as their dependencies allow.
- The labels come from what a step does (writes a new format, sends a transaction, deletes data), not from how its title reads.
- Code decides, the model proposes. The page says which one produced the answer on screen.

## Run it locally

```bash
cd projects/rollout-reversibility-checker
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Labels** (`domain.py`): `format`, `onchain` and `delete` effects are one-way; `binary` and `config` are reversible; `check` changes nothing.
- **Blocking rules:** `needs-later` (runs before a dependency), `unchecked` (one-way with no check earlier), `no-check-after` (one-way with no check later). Any blocked step makes the plan no-go.
- **Safe order:** a dependency-respecting sort that picks reversible steps, then checks, then one-way steps.
- **Verifier:** labels, blocked steps with their reasons, and the verdict must all equal the recomputed values.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; an unusable reply falls back to the deterministic answer and the page says so.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. The cases are written for this repo, so the eval gates the rules, not accuracy on real plans.
- **Limits:** each step's effect and dependencies are declared in the case; the demo does not read real deploy tooling. Restart clears the audit list.
