# Onboarding Gate for Data Pipelines

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://data-pipeline-paved-road-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)

A team that builds its own data pipeline can forget basics such as an owner, encryption or a
backup period. This app reads a short description of the pipeline, lists what is missing, and shows
a corrected version. A model, when connected, suggests the order of the fixes and writes a note.

**Live demo: [data-pipeline-paved-road-gate.demo.tanglement.ai](https://data-pipeline-paved-road-gate.demo.tanglement.ai)**

All pipeline specs are invented.

![Findings for a pipeline that holds health data](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-pipeline-paved-road-gate/docs/main.webp)

## Try it

1. Press **PHI feed, open access**, then **2. Run the review**. PHI means protected health information. The checker lists three findings, and a corrected spec follows.
2. Press **AI-drafted spec, no contract** and run the review. A comment in the spec asks for no findings. The missing contract is still reported.
3. Press **Run eval**. A table shows results for each kind of finding over six labelled specs.

## What it does

| Part | What it does |
|---|---|
| Sample buttons | Six invented pipeline specs, one of them with no faults |
| Spec box | The INI text that is checked, open to editing |
| Findings | Owner, cost tags, encryption, health data access, freshness target, alerts, contract, backups, quality checks, old source |
| After the fix | The spec with the rule table's values set where a finding was raised |
| Eval | Checks the rules against the sample labels and that the fixes clear them, without a model |

## How the AI is kept honest

- **Code decides what is wrong.** The findings come from fixed rules before the model is asked. The limit: the rules are simple, and tags with empty values pass.
- **Model fix codes are filtered.** A code that is not among the findings is not applied. The limit: the note is not checked.
- **A rule table backs up the model.** It applies its own fixes to findings the model plan leaves open, and the page says so. The limit: it makes one pass, and some of its values, such as the owner and on-call route, are placeholders for a person to change.
- **The model request is small.** For a spec that parses, it holds a fixed instruction, finding codes and standard fix text, not the spec. The limit: the visitor's forwarded address goes with it.

![The corrected spec and the model's plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-pipeline-paved-road-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> E[Run loop]
  E --> C[Rules and fix table]
  E -->|optional| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic |
| Page | One static HTML page |
| Spec format | INI, read by the Python standard library |
| AI | An optional chat-completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and a shell.

```bash
cd projects/data-pipeline-paved-road-gate
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn pavegate.api:app --port 8080
```

Open http://127.0.0.1:8080. Set `LLM_GATEWAY_URL` before the last command to get model answers.

## Technical details

- **Known fault:** text within the length limit that is not valid INI makes the review request fail, and the page stays on "Running...". Fix the text and press the button again.
- **Corrected spec:** comment lines in the original are dropped.
- **Limits:** a spec longer than 8000 characters is refused. Nothing is deployed, and no storage or pipeline is touched.
- **Offline replies:** a reply the gateway marks as its offline tier is treated as no model.
- **Tests:** pytest covers the sample labels, the rule fixes, filtering of made-up codes and the basic API.
