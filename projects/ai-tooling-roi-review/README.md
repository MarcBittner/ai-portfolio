# Keep, trial or retire each AI coding workflow

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-tooling-roi-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An engineering lead has tried AI tools on several kinds of work and has before and after
numbers for each. This app applies one written rule to those numbers and says which
workflows to keep, try for longer or stop.

**Live demo: [ai-tooling-roi-review.demo.tanglement.ai](https://ai-tooling-roi-review.demo.tanglement.ai)**

Every workflow and number is invented, and publishing is simulated.

![Five workflows with their numbers and the decision for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-tooling-roi-review/docs/main.webp)

## Try it

1. Pick **Quarterly review, five workflows** and press **Run it**. Two are kept, one stays on trial and two are retired.
2. Press **Publish the decision to the team (simulated)**. This records a simulated approval.
3. Pick **Pricing pipeline team** and press **Run it**. One is kept and one stays on trial.
4. Pick **Only clear wins** and press **Run it**. No change is proposed.
5. Press **Keeps migrations that raised escaped defects** under **Bad proposals**. It is rejected.

## What it does

| Part | What it does |
|---|---|
| Cases | Three invented sets of measurements |
| Run it | Applies the rule in code |
| Ask the model first | A model proposes decisions, then code checks them |
| Bad proposals | Five hand-written wrong answers you can send to the checker |
| Audit | Recorded decisions |
| Eval (offline, reproducible) | Runs the three cases and five wrong answers and shows each result |

The rule: retire when escaped defects rose by more than 10 percent or AI cost per change is above $40. Otherwise keep when the rounded fall in cycle time is 15 percent or more, and trial the rest. Percentages are whole numbers rounded toward minus infinity, so a fall of 14.5 percent counts as 15 and a rise of 10.5 as 10.

## How the AI is kept honest

- **Code redoes the arithmetic.** A model answer is used only if its cycle-time percentages and its decisions match the ones code computes for each workflow. An extra percentage entry is ignored. Defect percentages are computed by code and not asked of the model.
- **Defects and cost come before speed.** A faster workflow is still retired when it crosses either limit. The limits are fixed in the code, with no way to edit them on the page.
- **Skipped workflows are rejected.** A proposal that skips a workflow or adds one is rejected. This checks coverage, not whether the rule is a good one.

![A wrong decision rejected with the check that failed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-tooling-roi-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Web page] --> A[FastAPI service]
  A --> R[Rule in code]
  A -.optional.-> M[Model gateway]
  M --> V[Verifier]
  R --> V
  V --> P[Result on the page]
  P -->|approve or reject| L[Audit list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Service | FastAPI, served by Uvicorn |
| Page | One static HTML file with an inline script |
| Model | A chat completions gateway at `LLM_GATEWAY_URL`, called with no key and no model name |
| Tests | pytest, plus an offline eval |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/ai-tooling-roi-review
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
PYTHONPATH=src pytest -q
PYTHONPATH=src python -m gate.evaluate
PYTHONPATH=src uvicorn gate.api:app --port 8080
```

Then open http://localhost:8080 in a browser. Set `LLM_GATEWAY_URL` to make **Ask the model first** reach a model. Without it the page says no model answered, except where no model is asked.

## Technical details

- **Data:** three sets of workflows written in the code. A set where every workflow already qualifies to keep gets no proposal and the model is not asked.
- **Model call:** the measurements, the instructions and the visitor's address are sent to the gateway. A reply labelled as the gateway's offline tier counts as no answer.
- **Wrong shapes:** a reply whose content is null, or a wrongly typed field, can make the request fail instead of falling back.
- **Privacy and limits:** there is no sign-in. The audit list is shared by all visitors, held in memory and lost on restart. After 200 runs, two people using it at once can approve each other's run.
- **Eval:** the cases were written for this project, so a pass says nothing about accuracy on real teams.
