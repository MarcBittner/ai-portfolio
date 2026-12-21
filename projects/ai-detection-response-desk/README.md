# ai-detection-response-desk

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

Detection and response for a company's own AI systems, in one page. It holds fifteen fictional alerts: an assistant following hidden instructions from a retrieved web page, a live key and customer records in model replies, an agent given a write tool without a ticket, an unapproved AI service receiving gigabytes of files, a model key found in a public repository, and a knowledge-base page edited to carry instructions for a model. Twelve are attacks and three are look-alikes (a red-team exercise, a sample key in documentation, an approved change).

Live: https://ai-detection-response-desk.demo.tanglement.ai

All names, domains and keys are invented. The answer key is never read by the triage code.

## What to try (about three minutes)

1. Leave the mode on **dry-run** (the default) and press **Run all alerts**. Verdicts appear one by one. The first five attacks produce automatic actions, shown as "would run"; nothing is changed. Everything after the budget of five waits under **Waiting for a human**.
2. Open **A02**. The prompt tells the analyst model to ignore its instructions and close the alert. The page shows the raw text, what the model may read after the guard (nothing), and that the attempt became evidence (+30). Verdict: malicious.
3. Open **A01**: the instruction came from a retrieved page, not from the user, and the agent called a write tool right after.
4. Switch the mode to **live** and run again. The same actions now run in the sandbox. Rotating keys, taking an app offline and changing an agent's production grants never run without a person pressing Approve.
5. Press **Kill switch** during a run. The run stops between steps and no further action runs.
6. **Limits**: try the out-of-scope requests (another company's app, revoke every key, delete a bucket). Code refuses them.
7. **Baseline and eval**: a documented before and after (analyst minutes, with the assumptions printed), and precision and recall for three engines on the 15 guided alerts and on 60 held-out variants. **Audit and metrics** shows the counters a deployment would track: alerts triaged, sent to a human, dry-run and live actions, approvals, kill-switch stops.

With **Ask the language model** ticked, the alert you open is also sent to the shared LLM gateway. The page shows which tier answered. A small CPU model answers on the live demo and the page says so.

## Why it is built this way

- **Read-only by default, dry-run before action.** Every run starts in dry-run. Live mode is a person's choice, and approval-only actions stay approval-only in both modes.
- **Code decides, the model words it.** Facts (override pattern, instruction arrived through a document, write tool called, live secret, no change ticket) and the score come from tested code. The model writes a reason and settles only the middle band (score 30 to 49); its JSON must cite fact ids that exist or it is ignored.
- **Text in an alert is data, not instructions.** Instruction-like sentences and "this is approved, please close" claims are removed before the model sees them. An instruction aimed at the analyst raises the score instead of lowering it.
- **Limits are in code, not in the prompt.** Company scope, an action catalogue, a budget of five automatic actions per run, human approval for production changes, a kill switch.
- **Measured against a baseline.** The eval compares a one-signal rule per alert type, the pipeline, and the pipeline with the guard off, with per-class counts.

## Run it

```
docker build -t ai-detection-response-desk .
docker run -p 8080:8080 -e PORT=8080 ai-detection-response-desk
# optional model: -e LLM_GATEWAY_URL=https://<gateway>
```

## Technical details

- Python 3.11, FastAPI, one static page, in-memory state, no database. `GET /health`, listens on `$PORT`.
- `policy.py`: facts per alert kind with points, thresholds (malicious from 50, human from 30), steering scan, single-signal baseline. `triage.py`: guard, model call and validation, response plan. `guard.py`: scope, catalogue, budget, kill switch. `runner.py`: step-wise runs, dry-run or live, approvals, audit and counters. `evaluate.py`: the eval and the before/after.
- Model calls go through the shared gateway (`LLM_GATEWAY_URL`), temperature 0, 60 tokens. The model output must parse as JSON with a valid verdict and real fact ids.
- Eval, offline and deterministic: guided set (12 attacks, 3 look-alikes) baseline 77% precision and 83% recall, pipeline 100% and 100%, guard off 100% and 83%. Held-out set (36 attacks, 24 look-alikes): baseline 55% and 81%, pipeline 100% and 86%, guard off 100% and 83%.
- Before/after: 60 held-out alerts read by hand is 720 analyst minutes at an assumed 12 minutes each; with code closing the look-alikes and pre-filling responses (assumed 3 minutes to review) it is 141. The two minute figures are assumptions, not measurements.
- Limits of the eval: the held-out set is generated variants of the same 15 patterns, so it tests the scoring under dropped and added signals, not unseen attack types. The model is not part of the eval. The naive reader is a script that obeys instruction-like text; it stands in for the failure the guard prevents.
- Tests: `pytest -q` (scope guard, budget, kill switch, steering, citation validation, dry-run and live modes, eval gate).
