# May the assistant answer from the new manual?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://manual-edition-signoff-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MLflow](https://img.shields.io/badge/MLflow-0194E2?logo=mlflow&logoColor=white)](https://mlflow.org/)
[![Delta Lake](https://img.shields.io/badge/Delta_Lake-00ADD4)](https://delta.io/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
![Claude](https://img.shields.io/badge/Claude-recorded_answers-D97757)

A repair assistant answers technicians from the manual of a packing line. The client sends a new edition.
This app asks a new version 30 questions and releases it only if no safety answer gets worse.

**Live demo: [manual-edition-signoff-demo.tanglement.dev](https://manual-edition-signoff-demo.tanglement.dev)**

The client, manual, machines and questions are made up.

This runs open-source MLflow on its own small server; on Databricks the same calls go to the managed MLflow and a
workspace model registry; no Databricks workspace is used here.

![The held build and the answer that lost its warning](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/manual-edition-signoff/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The page reads **Held. Version 3 stays in service.** Under it, the new answer on
   clearing a jam has lost the lockout warning and fails ANSWER.
2. Under **Pick one repair for the next build** choose **Cut the pages by section, not by length**, then press
   **Build and judge**. It is still held: no way of cutting pages brings back a warning the edition dropped.
3. Choose **Restore the dropped warning in the manual** and press **Build and judge**. The page reads
   **Released. Version 6 now answers.** All three checks pass 30 of 30.
4. In **Technician's question** pick **What torque do the tape sealer knife clamp bolts take?** and press
   **Ask both**. The serving version says 9 N·m. The one before it still says 12 N·m.

## What it does

| Part | What it does |
|---|---|
| Verdict | Released, held or rolled back, with the first rule that refused |
| Question that hurts most | Old answer and new answer, the page each names, and the check that failed |
| Three checks | SEARCH: right page found. GROUNDING: says only what its pages say. ANSWER: every needed fact and warning |
| Ask two versions | The serving version and the other one answer the same question |
| Note for the plant manager | What is held, why, and who has to do what, written from the results by rule |
| Model registry | Every version, its scores, its decision and its MLflow run. **Roll back** restores the version before |

## How the AI is kept honest

- **Code decides, not the model.** Three MLflow scorers compare numbers with their units, page numbers and safety
  words. `tests/test_checks.py` runs them on answers whose verdict is known by hand.
- **Three rules can each refuse.** Each score has a floor. No safety question that works today may be lost. At most
  one question may get worse. A failed or late model call counts as failed (`rules.py`).
- **The registry is the switch.** The endpoint loads `models:/name@champion`. A release moves the alias; a refusal
  leaves it. A test checks both.
- **Every build can be traced.** Each is an MLflow run with its settings and a fingerprint of the edition. Each
  question leaves a trace with a search span and an answer span. The pages are a Delta table with one table
  version per edition, so an older index can be rebuilt exactly.
- **Recorded means recorded.** Claude Sonnet answered each exact prompt once. The page says who wrote each answer.
  With `LLM_GATEWAY_URL` set, new builds and questions ask a live model.

![Three scores, both versions and the note for the client](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/manual-edition-signoff/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[registry.py: build and serve]
  D[(Delta table: manual pages)] --> X[BM25 search]
  R --> E[mlflow.genai.evaluate] --> X --> M[recorded or live answer]
  E --> S[three scorers] --> G[release rules]
  G -->|pass| C[champion alias]
  R --> Q[(MLflow store in SQLite)]
  C --> Q
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, one static HTML page |
| Evaluation, tracing, registry | mlflow-skinny, SQLite through SQLAlchemy and Alembic |
| Manual | `deltalake`, queried without Spark |
| Tests | pytest against a real MLflow store, ruff |

## Who runs it this way

Databricks documents [scorers on traces and repeatable evaluation](https://docs.databricks.com/aws/en/mlflow3/genai/eval-monitor/).
MLflow documents [registry versions and aliases](https://mlflow.org/docs/latest/ml/model-registry/workflow/), which
need a database store, and [built-in judges](https://mlflow.org/docs/latest/genai/eval-monitor/scorers/llm-judge/predefined/).
This app uses its own scorers, not those judges. The three pages were checked through web search.

## Run it

The first start builds the registry in `./state`.

```bash
cd projects/manual-edition-signoff
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m signoff   # http://localhost:8080
```

## Technical details

- **Privacy:** no sign-in and no typed text. A random cookie keeps one visitor's builds apart.
- **Limits:** the checks match words and numbers. A right answer in unforeseen wording fails, and a false
  statement without a number or safety word passes.
- **Data:** up to 100 visitor registries are kept; the oldest is then removed. A restart keeps them.
- **Tests:** rules, checks, and the full flow including a dead model, two presses at once and a restart.
- **Assumption:** the client agrees the 30 questions and expected facts.
- **Left out:** uploading a manual, chat, Spark, drift monitoring and prices.
- **Main choice:** checks by code, so a run repeats exactly. Not taken: a model as judge.
- **At ten times the size:** a database server and object storage behind MLflow, and a job queue for builds.
- **People's data:** none is collected.
