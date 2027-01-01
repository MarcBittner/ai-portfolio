# May the assistant use the new manual?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://manual-edition-release-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MLflow](https://img.shields.io/badge/MLflow-0194E2?logo=mlflow&logoColor=white)](https://mlflow.org/)
[![Delta Lake](https://img.shields.io/badge/Delta_Lake-00ADD4)](https://delta-io.github.io/delta-rs/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
![Claude Sonnet, recorded](https://img.shields.io/badge/Claude_Sonnet-recorded-D97757)

An AI assistant answers technicians from a client's maintenance manual. When a new edition arrives, this app asks it 30 questions and releases it only if the answers stay safe and right.

**Live demo: [manual-edition-release-check-demo.tanglement.dev](https://manual-edition-release-check-demo.tanglement.dev)**

The packing line, its manual and the questions are made up.

![The new edition held, with the old and new answer side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/manual-edition-release-check/docs/screenshot.png)

## Try it

Press **Reset sample data** first.

1. The page opens on **Held. Version 3 stays in service.** Below it, the new answer to a jammed tape head no longer says to lock out the machine.
2. Leave **Cut the manual into search passages by section, not by length** picked and press **Build and judge**. It stays held, because 2 safety questions still fail.
3. Pick **Keep each warning attached to its procedure** and press **Build and judge**. One safety question still fails.
4. Pick **Restore the dropped warning in the manual, as the client would** and press **Build and judge**. You see **Released. Version 7 is now in service.**
5. Press **Roll back**. The page reads **Rolled back. Version 3 is in service.**

## What it does

| Part | What it does |
|---|---|
| Verdict and repairs | Held or released, the deciding rule, and one repair to add |
| The question that hurts most | Old and new answer, pages read, and the failed step: search, grounding or answer |
| Scores and note | Three counts against their floors, and a plain note for the plant manager |
| Ask both | Any of the 30 questions, to the serving and the held version |
| Versions | Every registered version, and Roll back |

## How the AI is kept honest

- **Release rules are code.** Search, grounding and answer need 27, 29 and 26 of 30. Every safety question must pass. At most one question the serving version got right may now fail.
- **A lost answer is a wrong answer.** A failed or late answer counts against all three scores and is never skipped.
- **Numbers are compared by code.** Quantities with units and part codes in an answer must appear in the passages it was given. The checks do not judge what a sentence means.
- **The registry decides who serves.** The app loads the model behind the MLflow alias `champion`. A release moves the alias and a refusal leaves it.
- **Recorded answers are marked.** A Claude Sonnet model wrote each once, from its saved prompt.

![A released version with its scores and version list](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/manual-edition-release-check/docs/detail.png)

## Who runs it this way

- [Databricks: evaluate agents with MLflow](https://docs.databricks.com/aws/en/mlflow3/genai/eval-monitor/): traces are scored by code or judge scorers, which run again in a repeatable evaluation.
- [MLflow: model registry workflows](https://mlflow.org/docs/latest/ml/model-registry/workflow/): versions and aliases, on a database-backed store.
- [MLflow: built-in judges](https://mlflow.org/docs/latest/genai/eval-monitor/scorers/llm-judge/predefined/): how scorers reach the evaluation. Here they are code.

This runs open-source MLflow on its own small server. On Databricks the same calls go to the managed MLflow and a workspace model registry. No Databricks workspace is used here.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[desk.py: build, judge, release]
  E[(Delta table: one version per edition)] --> D
  D --> V[mlflow.genai.evaluate with three scorers]
  D --> R[(MLflow runs, traces and registry in SQLite)]
  R -->|champion alias| M[assistant_model.py: search and answer]
  M --> C[recordings.json]
  M -.->|Ask both, if set| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page and API | One HTML file; Python 3.11, FastAPI, Uvicorn |
| Model lifecycle | mlflow-skinny: runs, traces, evaluation, registry |
| Data | deltalake for the manual pages, SQLite for MLflow |
| Search | BM25 keyword search, written here |
| AI | Recorded Claude Sonnet answers; optional `LLM_GATEWAY_URL` |
| Tests and container | pytest, ruff, Docker |

## Run it

Needs Python 3.11. The first start builds four versions and takes a few seconds longer.

```bash
cd projects/manual-edition-release-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests && pytest -q
python -m editioncheck
```

Then open http://localhost:8080. Or run `docker build -t edition-check . && docker run -p 8080:8080 -m 256m edition-check`.

## Technical details

- **Privacy:** no sign-in, no typed text; a random cookie keeps visitors apart.
- **Limits:** one author wrote the manual, questions and answer keys, and search is easy here.
- **Limits:** "you need not lock out" would pass the word check.
- **Limits:** only Ask both calls a live model.
- **Data:** editions of 35 and 39 pages and a corrected copy, in `manual/`.
- **Tests:** release rules, ten hand-judged answers, refusal, roll back, lost answers, double press, restart.
- **Store:** fresh after a restart, and after 100 builds.
- **Assumption:** a client would set the floors and the margin.
- **Left out:** manual upload, chat and model judges.
- **Main choice:** code checks, not a model judge, which reads meaning better but may not repeat.
- **At ten times the size:** a search index, a build queue and a database server for MLflow.
- **Legal:** no names are stored. Logging who asked what would bring in the [GDPR](https://eur-lex.europa.eu/eli/reg/2016/679/oj).
