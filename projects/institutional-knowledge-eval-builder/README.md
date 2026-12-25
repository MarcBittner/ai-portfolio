# Eval sets built from policy documents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://knowledge-eval-builder.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team puts an AI search tool on its own policy documents and needs to know whether each new
version is better than the last. This app builds test questions from the documents, adds some
hand-written ones, scores three search methods against them, says why each failure happened, and writes a
report a customer can read.

**Live demo: [knowledge-eval-builder.demo.tanglement.ai](https://knowledge-eval-builder.demo.tanglement.ai)**

The three customers and their policies are fictional.

![Test questions built from a policy, with scores for three search methods](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/institutional-knowledge-eval-builder/docs/main.webp)

## Try it

1. Press **1. Health system: build, score, improve**. Questions appear with answers and source sections (a few have no answer on purpose), then a table scores methods v1, v2 and v3 on each one.
2. Press **2. County office: what failed and why**. The v2 failures are listed with their causes, and a report and feedback for the platform team follow.
3. Press **3. Lab: a stale revision and a conflict**. Two current documents disagree on a deadline, so the set is marked DRAFT and those items are left out of the score. v2 also quotes a superseded revision.
4. Press **4. Show the eval gate** to see the pass or fail checks and the known misses.
5. Paste your own policy text into the box at the bottom and press **Build eval set from my text**. The table below the box lists the questions it could build.

The three search methods are fixed rules, not language models. A model is used only by
**5. Let a model answer (live)**, **Answer the items v2 got wrong** and **Propose a new eval item
for this section**.

## What it does

The app is one page with these parts.

| Part | What it does |
|---|---|
| Customer documents | Picks a customer and shows each document, revision and status |
| Build the eval set from the documents | Lists each question, its answer, source section and source check |
| Score the candidate workflows | Scores v1, v2 and v3 item by item |
| Diagnose the failures | Lists one method's failures with their causes, and a fix for the main cause |
| Iteration report | A readable report, plus feedback for the platform team |
| Model in the loop | Asks a model about some v2 failures, or to propose a new item |
| Eval gate | Runs the pass or fail checks |
| Your own document | Builds questions from pasted text |

## How the AI is kept honest

- **A generated answer comes from its quoted sentence.** A question with an answer is scored only if the quote is word for word in a cited section and contains the answer. Limit: this does not check that the question makes sense.
- **Old revisions and known disagreements are held out.** In the built set, superseded documents produce no questions, and items on a detected conflict are left out with the reason shown. Limit: conflicts are found only between two documents with overlapping rule wording, and a model-proposed item is not checked for them.
- **Scores work without a model.** Scoring, causes and the report are computed by code, so they give the same result on each run. Limit: the documents and rules were written together, so the scores are a regression check, not a benchmark.

![The lab customer, where two documents disagree and the set stays in draft](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/institutional-knowledge-eval-builder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Policy documents] --> B[Item builder and source checks]
  B --> W[Methods v1, v2, v3]
  W --> S[Scores and diagnosis]
  S --> R[Report and gate]
  B -.-> M[Model gateway, optional]
  P[Browser page] --> A[FastAPI app] --> B
```

## Stack

| Layer | Choice |
|---|---|
| API | Python, FastAPI, Pydantic |
| Search | BM25 and keyword rules written in the project |
| Data | Fictional documents held in code, no database |
| Page | One HTML file with a short script |
| Model | Optional, reached through a chat gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/institutional-knowledge-eval-builder
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Then open http://127.0.0.1:8031 in a browser.

## Technical details

- **Privacy:** pasted text is processed in the request and not saved by the app. That box does not call a model.
- **Model off:** without `LLM_GATEWAY_URL`, the model buttons say that no model answered.
- **Limits:** pasted text must be between 20 and 6000 characters.
- **The eval gate:** it includes checks that deliberately broken items are rejected and that each version scores higher than the one before.
- **Not included:** file upload, sign-in, saved results and a real customer connector.
