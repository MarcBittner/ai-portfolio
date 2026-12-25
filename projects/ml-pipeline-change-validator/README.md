# A quality gate for changes to a clinical risk model

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ml-pipeline-change-validator.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team upgrades a library or changes how data is cleaned, and a model that scores patient risk may
get worse without anyone noticing. This app trains the model again after a change and says whether
quality held, for all patients and for older and younger ones.

**Live demo: [ml-pipeline-change-validator.demo.tanglement.ai](https://ml-pipeline-change-validator.demo.tanglement.ai)**

All patients and data are invented.

![A rejected change with the scores by patient group](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ml-pipeline-change-validator/docs/main.webp)

## Try it

1. The page opens on the baseline run: three steps with their hashes, and scores by age group.
2. Press **Library upgrade: float32 maths**. The data step is reused and the gate says ACCEPT.
3. Press **Preprocessing change: missing lab value becomes 0**. The gate says REJECT: AUC falls from 0.936 to 0.745.
4. Press **Preprocessing change: drop rows with a missing lab value**. The overall scores improve, but the share of patients aged 55 and over falls from 41% to 33%, so the gate rejects it.
5. Press **Worker killed during training**, then **Re-run (resume)**. The data step is reused. Then press **Draft the review note with the model**.

## What it does

| Part | What it does |
|---|---|
| Change buttons | A baseline, four changes and one killed worker |
| Steps | Prepare, train and evaluate, each with its artifact hash and whether it ran or was reused |
| Scores | AUC, accuracy and Brier score for all, under 55, and 55 and over |
| Review note | A note written by code, which a model may reword |

## How the AI is kept honest

- **Code decides the verdict.** Fixed limits compare the new run with the baseline; the model only rewords the note. Limit: the limits are constants chosen for this demo.
- **A model note is checked before it is shown.** It is refused when a number the check picks out is not in the code-written note, or when it has the word ACCEPT or REJECT for the opposite verdict and not the right one. Limit: numbers written as words and most changes of meaning pass.
- **A change can fail while the overall scores improve.** The gate also checks accuracy in each age group and whether the share of older patients shrank. Limit: it looks at age only.
- **Finished steps are reused.** A step is stored under a hash of its settings and the step before it, so after a failed training run the data step is not repeated. Limit: the hash does not cover the code itself.

![A killed worker with the failed training step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ml-pipeline-change-validator/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> P[Prepare] --> T[Train] --> E[Evaluate]
  P --- C[(Cache by hash)]
  T --- C
  E --- C
  E --> G[Gate against the baseline]
  G --> N[Code-written note]
  N --> M[Model gateway, optional]
  M --> V[Note check]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python, FastAPI, Uvicorn, Pydantic |
| Model being checked | A small regression model written in plain Python |
| Page | One static HTML page with its own script |
| Note wording | A chat-completions gateway, set with `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or later with venv.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
# export LLM_GATEWAY_URL=http://your-gateway   (optional)
uvicorn mlpipe.api:app --port 8080
```

## Technical details

- **Limits:** a change is rejected when, against the baseline, AUC falls by more than 0.01, accuracy by more than 0.02, the Brier score rises by more than 0.01, accuracy in an age group falls by more than 0.03, or the share of patients 55 and over in the test set falls by more than 5 points.
- **Data:** 700 invented patients from a fixed seed. Older patients miss the lab value more often.
- **The library change** is modelled by rounding the weights to float32. No real library is upgraded.
- **The killed worker** is an injected failure. The cache is shared by all visitors, so once someone has re-run it, training succeeds until the app restarts.
- **Endpoints:** `GET /health`, `GET /api/scenarios`, `POST /api/run`.
- **Not included:** GPUs, a training framework, distributed scheduling or stored artifacts; the cache is in memory.
