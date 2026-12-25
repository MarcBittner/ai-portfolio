# Eligibility Classifier Lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://eligibility-classifier-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A shop that accepts pretax health money has to decide which products qualify. A wrong "yes"
breaks the rules and a wrong "no" loses a sale. This lab lets a team try a new way of
deciding, read its mistakes and see whether it is safe enough to ship.

**Live demo: [eligibility-classifier-lab.demo.tanglement.ai](https://eligibility-classifier-lab.demo.tanglement.ai)**

The products, the labels and the eligibility rules are invented. This is not tax advice.

![An evaluation run with its scores and verdict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/eligibility-classifier-lab/docs/main.webp)

## Try it

1. Open the page. The current classifier, retrieval-v1, has already run. With no pinned cases it is 83.8% accurate, approves 8 of 27 excluded products and is blocked.
2. Choose retrieval-v2 and press **Run eval**. No excluded product is approved and the verdict is passed.
3. Under **Failed cases** click one. You see the product, the human label, the answer, the rule it cited and why it is wrong.
4. Under **Failure clusters** press **Turn into regression cases** on one group. Those products are added to later runs.
5. Choose retrieval-v2-wide and press **Run eval**. With no pinned cases it scores higher than the current classifier. It is blocked for the sleep and environment groups.

## What it does

| Part | What it does |
|---|---|
| Run an experiment | Runs one of three classifiers, with four switches you can change |
| Failed cases | Shows each wrong answer with its cited rule |
| Failure clusters | Groups mistakes by answer and cause, and suggests the next test |
| Can a language model label this set? | Compares a model's labels with the human ones |
| Try your own product | Classifies a product you type |

## How the AI is kept honest

The classifiers are rules and word matching. A language model is optional.

- **The gate does not use the model.** It compares a candidate's answers with the human labels and with the current classifier. The limit: it reports a verdict and deploys nothing.
- **Code turns a model reply into a label.** Three rules are offered, and code looks for one of their ids near the start of the reply. Two different offered ids there cancel each other. The limit: the words around the id are ignored, so "Not R3" is read as R3. Some replies of the wrong shape give a server error, and calibration can stay at running.
- **A wrong approval is counted on its own.** A candidate is blocked for more than one in a product group or more than 10% overall, even when its accuracy rose. The limit: the set is small and written by hand, so a pass says little about real products.
- **A pinned mistake is scored again.** It joins later runs as an extra case. The limit: the command line reads the base set alone, without pinned cases.

![The failure clusters of a run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/eligibility-classifier-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  C[cli.py] --> E[evaluate.py gate]
  A --> E
  E --> K[classifiers.py]
  A --> S[(SQLite runs and pins)]
  A -.->|optional| L[llmclf.py]
  L -.-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Word matching | TF-IDF written in Python |
| Data | SQLite |
| Page | One static HTML file with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/eligibility-classifier-lab
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m eligibility_lab eval --candidate retrieval-v2
uvicorn eligibility_lab.api:app --port 8080   # http://127.0.0.1:8080
```

The `eval` command exits with 1 when the verdict is blocked. To use a model, set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions`. The app sends no key and no model name.

## Technical details

- **Data:** 80 products in four groups: nutrition, fitness, sleep and environment. Each has two annotator labels and a final one. Their agreement is scored with Cohen's kappa, which must reach 0.80.
- **Gate:** overall accuracy may not fall below the current classifier, and no product group may lose more than 2 points.
- **Calibration:** a model counts as trusted at 75% agreement. No label is taken from a reply the gateway marks as offline.
- **Limits:** by default each visitor gets an allowance of 30 per 10 minutes for model requests. The visitor is taken from `X-Forwarded-For` when sent, which a caller can set.
- **Privacy:** no sign-in. Runs and pinned cases are shared and kept in a SQLite file. With a model, product text and a client address go to that server.
- **Tests:** they cover the metrics, the classifiers, the gate, the stored report for retrieval-v2, the API and stubbed model calls.
- **Not included:** a trained model, real products and legal eligibility rules.
