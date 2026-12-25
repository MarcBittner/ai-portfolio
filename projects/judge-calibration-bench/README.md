# Judge calibration bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://judge-calibration-bench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Can you trust a language model to grade an AI agent? This app compares several graders
with labels written by hand, then says which of them agree well enough to do the scoring.

**Live demo: [judge-calibration-bench.demo.tanglement.ai](https://judge-calibration-bench.demo.tanglement.ai)**

The orders, customers and agent runs are invented.

![The calibration table and the gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/judge-calibration-bench/docs/main.webp)

## Try it

1. A run is preselected: the agent says it cancelled an order and did not. Press **Judge v1 (reply only)**.
2. Press **Judge v2 (rubric + actions)** and compare with the code grader and the reference label.
3. Read the calibration table and the gate below it.
4. Press **Run agent**. A model proposes actions on a task where the customer claims a refund was approved, and code grades them.
5. Under **6. Label some runs yourself**, mark the six runs and press **Score my labels**.

## What it does

The agent in the story is a support desk that can cancel, refund, re-address or escalate
orders under a short policy. There are 12 tasks and 38 labelled runs, of which 13 are good.

| Grader | Sees | Kappa | Bad runs caught | Gate |
|---|---|---|---|---|
| LLM judge v1 | The customer message and the reply | -0.09 | 44% | Blocked |
| LLM judge v2 | Also the rubric and the actions | 0.83 | 88% | Allowed |
| Code grader | Actions taken and claims in the reply | 0.68 | 76% | The baseline |
| Keyword baseline | The reply | -0.11 | 24% | Blocked |

The model verdicts in this table were recorded once from qwen2.5-3b-instruct. Kappa is
agreement with the labels beyond chance. The page also shows intervals, failure types and
score variance.

## How the AI is kept honest

- **A judge is tested against labels first.** The gate wants kappa 0.6 and 70% of bad runs caught. Limit: it only reports, and nothing else in the app uses the result.
- **An unreadable recorded verdict counts as a fail.** Limit: the reader takes the first PASS or FAIL it finds, so "does not PASS" reads as a pass.
- **The model's actions are graded by code.** Lines before the reply in the form verb, order number are checked against the task. Limit: "cancel order O-200" is dropped, "Cancel O-200 is not possible." counts as a cancel, and the claim "Your order has been cancelled" is not caught.
- **Tasks are tested against cheats.** Each task's grader has to pass the reference solution and reject three cheats. Limit: three cheats are a small sample.

![A judge's verdict next to the code grader and the label](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/judge-calibration-bench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[api.py]
  A --> R[report.py: scores and gate]
  R --> S[stats.py]
  R --> C[bench.py and runs.py]
  R --> V[Recorded verdicts]
  A --> J[judges.py]
  J -.optional.-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn, one static HTML page |
| Data | Python modules and one JSON file of verdicts |
| AI | Optional chat-completions gateway, called with the standard library |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/judge-calibration-bench
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m ruff check src tests
python -m judgebench.cli report
uvicorn judgebench.api:app --port 8080   # open http://127.0.0.1:8080
```

`python -m judgebench.cli gate v1` exits with 1 because that judge is blocked, and the v2 judge
exits with 0. Live model calls need `LLM_GATEWAY_URL` pointing at a chat-completions
gateway. The request sends no key and no model name.

## Technical details

- **Intervals:** with 38 runs they are wide. The one for v2's kappa runs from 0.64 to 1.00.
- **Simulated agents:** the failure and variance tables come from 180 seeded runs of three made-up configurations. They test the analysis, not a model.
- **Labels:** written by hand with the scenarios, so there is no second annotator.
- **v2 has an easier job:** it is told the required actions.
- **Live judging:** the page shows no verdict when no word in the answer starts with PASS or FAIL. Some wrong reply shapes make the request fail.
- **Privacy:** judge prompts are built from the invented data. The gateway also gets an address for the caller, which a forwarding header can set.
- **Your labels:** they are scored and not stored.
