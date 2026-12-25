# Document model eval lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://figure-document-model-eval-lab-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

A lending team has to sort incoming documents, such as pay stubs, bank statements and tax returns.
This lab trains several small models to do it, tests them on the same documents, and checks each
against release limits before recommending one. It also estimates the hours that could save.

**Live demo: [figure-document-model-eval-lab-demo.tanglement.dev](https://figure-document-model-eval-lab-demo.tanglement.dev)**

The documents and workloads are invented.

![The model comparison table and release gates](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/document-model-eval-lab/docs/main.webp)

## Try it

1. Press **Run experiment** with the slider at 64. A table compares a keyword rules baseline with five trained models, and the recommended one passes five of five gates.
2. Read **Recommendation and release gates**: each gate shows the measured number against its limit.
3. Move the slider to 32 and run again. No model passes all the gates: the best one falls too far below the production figure.
4. Press **Show learning curve**. With 16 or 32 labelled documents, starting from a base model scores higher. In that table, with 128 or more, training from scratch does.
5. Under Try a document, press **Generate a noisy scan**, then **Classify**. You see the top three types and whether it is accepted or marked for human review.

## What it does

| Part | What it does |
|---|---|
| Train and compare | A table of scores, calibration error, size and speed, or the learning curve |
| Recommendation and release gates | The pick, five gates and a list holding the production entry and recent picks |
| Try a document | Makes a sample document or takes your text, and classifies it |
| Where to apply it first | Four workflows ranked by estimated hours saved for the effort |
| Model card | A summary of the pick, its scores and its limits |

## How the AI is kept honest

- **Models are scored on one test set.** It holds 480 documents, about half with simulated scan noise. Limit: the noise is swapped characters, not real scans.
- **Five gates check each trained model.** Score, score on noisy documents, calibration, margin over keyword rules and no real drop against production. Limit: the production score is a fixed number in the code.
- **The pick favours small models.** It takes the smallest model within 0.01 of the best score among those passing the gates. Limit: if none passes, it picks among the trained models and says so.
- **Unsure documents are marked for review.** A document below a confidence threshold is not accepted. Limit: the threshold is chosen on the test set itself.

![The learning curve of the two ways to train](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/document-model-eval-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  C[Generated documents] --> T[Training in NumPy]
  A --> T
  T --> E[Test set scores and gates]
  E --> R[Recommendation]
  R --> O[Hours estimate]
  R --> K[Classify a document]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI with Pydantic, run by Uvicorn |
| Models | Logistic regression and a one-hidden-layer network in NumPy |
| Page | One HTML file with its script inline |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/document-model-eval-lab
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn doc_model_lab.api:app --port 8080
```

Then open http://localhost:8080. No language model or gateway is needed.

## Technical details

- **Base models:** trained first on 1600 generated documents that use each type's common words, without its rarer jargon, then continued on the labelled sample.
- **Inputs:** words and word pairs hashed into 2048 slots.
- **Seeds:** the page uses fixed seeds for training and test documents. Timing figures vary between runs.
- **Shared state:** Classify uses the model from the latest run, which may be another visitor's. The list of recent picks is shared too.
- **Unknown documents:** there is no type for something else, so an accepted input of 3 to 4000 characters gets one of eight types.
- **Estimate:** hours saved rest on invented monthly volumes and minutes, and on the share the model accepts.
- **Privacy:** text you classify goes to the app's server. Its words stay in the server's memory until restart.
- **Not included:** images, deep learning frameworks, transformers or GPUs.
