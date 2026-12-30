# RAG release gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rag-release-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

A change to a document question-answering system (passage size, search method, result count, refusal
floor) can cut cost and quietly break answers. This app runs one test set against today's setup and the
change, scores retrieval, answers and refusals separately, and says ship or hold.

**Live demo: [rag-release-gate.demo.tanglement.ai](https://rag-release-gate.demo.tanglement.ai)**

The sample documents and questions are made up. Paste your own to use it; nothing is stored.

## How it works

- Retrieval: BM25, character three-letter vectors (not a neural embedding), or both merged by rank; optional rerank.
- Words are lightly normalised, with a short synonym list written for the sample.
- Answers in the scored run are cut from the retrieved passage, so a run is repeatable and calls no model.
- "Ask a model" (optional) sends one question and its passages to a language model and checks each sentence of
  the reply: every number must be in one passage, and most of its words. This check does not prove a sentence true.
- Gate: hold when a score is under its minimum, or a question that passes today would fail.
- Cost: tokens estimated at four characters each, at prices you enter.

## Run

```
pip install -e '.[dev]' && pytest
PYTHONPATH=src uvicorn raggate.api:app --port 8080
```
