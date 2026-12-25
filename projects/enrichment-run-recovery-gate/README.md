# Enrichment run recovery gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://enrichment-run-recovery-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An automated research job can fail halfway, after it has already sent an email or charged credits.
Retrying blindly can send or charge twice. This app reads the job's event log and offers one
recovery action, checked by code.

**Live demo: [enrichment-run-recovery-gate-demo.tanglement.dev](https://enrichment-run-recovery-gate-demo.tanglement.dev)**

The logs are invented, and applying a recovery is simulated.

![A recovery proposal with the checks run by code](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/enrichment-run-recovery-gate/docs/main.webp)

## Try it

1. The first case, a provider timeout, is already selected. Press **Run it**. You see retry-step on verify-email, the checks, and the recovery steps.
2. Press **Apply recovery (simulated)**. The decision appears in the Audit table.
3. Choose the case where the worker died after sending and press **Run it**. The answer is mark-done, so the email is not sent again.
4. Choose the case charged twice and press **Run it**: refund 12 credits. With a model set, press **Ask the model first** to have its proposal checked.
5. Under Bad proposals, press the first button, a retry after the email went out. It is rejected with the reason.

## What it does

The one page holds:

- **Cases:** six built-in logs covering a timeout, a crash after sending, a double charge, a missing profile, a dropped browser stream and a clean run.
- **Result:** one action, the checks and the recovery steps. The clean run gets no change.
- **Bad proposals:** hand-made wrong answers and the reason each is rejected.
- **Audit and eval:** recent recorded decisions, and an offline table of expected results.

## How the AI is kept honest

- **The rules fix the answer.** A model proposal must match the action, step, refund and evidence that code derives from the log. Its summary must be text of at most 300 characters, and what it says is not checked.
- **Refunds come from logged charges.** A permanent error refunds the charges of the first such step. With no permanent error, a repeated charge key refunds the second charge, even if the amounts differ.
- **Evidence has to be real.** The cited event ids must exist in the log and be the ones the rules used.
- **A bad reply falls back.** A rejected proposal, reply text with no JSON object, the offline tier or a failed call shows the rule answer and says so. Some malformed replies cause a server error.
- **Applying changes nothing outside.** It records a line in a shared audit list.

![An unsafe proposal rejected with its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/enrichment-run-recovery-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  L[Built-in event logs] --> R[Recovery rules]
  A --> E[Run engine]
  E --> R
  E -->|log text| M[Model server, optional]
  M -->|proposal| V[Verifier]
  R --> V
  V --> E
  A --> U[Audit list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Screen | One static HTML page |
| State | In server memory |
| AI | An optional model server, set with `LLM_GATEWAY_URL` |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/enrichment-run-recovery-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m gate.evaluate
uvicorn gate.api:app --port 8080
```

For model proposals, set `LLM_GATEWAY_URL` to the base address of a server that answers `/v1/chat/completions` without a key or a model name.

## Technical details

- **Rules, in order:** a permanent error, then a repeated charge key, then for each failed step a logged side effect or a transient error, then a stream drop. Errors are recognised by words such as 404 or timeout.
- **Privacy:** there is no sign-in. With a model set, asking it about a case that needs recovery sends it the built-in log and a caller address, which a request header can override. Visitors share the audit list.
- **Limits:** you cannot upload a log. A restart clears runs and audit. After 200 runs, new runs reuse one id, so a decision can land on another visitor's latest run.
- **Data:** six hand-written logs and seven hand-written bad proposals.
- **Eval:** 13 rows, one per case and per bad proposal, with no model call. The cases were written for this project, so they test the rules, not accuracy on real runs.
- **Tests:** 17 tests cover the rules, the model fallback, the decisions and the API.
- **Not included:** a real queue, database, provider or credit ledger.
