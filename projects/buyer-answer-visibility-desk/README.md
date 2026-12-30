# Buyer answer visibility desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://buyer-answer-visibility-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Buyers ask AI assistants which vendor to use. This app scores what the answers say about one brand,
shows which sources shaped them, and writes down what to change.

The company, rivals, sources and answers are invented. No answer came from a real assistant.

**Live demo: [buyer-answer-visibility-desk.demo.tanglement.ai](https://buyer-answer-visibility-desk.demo.tanglement.ai)**

## Try it

1. Read the score and the grid of 24 answers. Red cells leave the brand out.
2. Tap a red cell, press "Try a better answer" and watch the score move.
3. Read which sources are cited on answers without the brand, and copy the work list.
4. Check the weak sample page, then the fixed one.

## How it works

- `core.py` finds the brand and tracked rivals in each answer, scores it (named 50, first 30, own site
  cited 20), checks sentences about the brand against a fact sheet and ranks the work.
- `page.py` checks pasted HTML for a title, one heading, directly answered questions, JSON-LD and text
  that needs no JavaScript.
- The browser sends its edits with every request, so nothing is stored.
- Limits: no assistant or search tool is called, only the listed rivals are counted, fact checks are
  text patterns that miss other wordings, and the page check is not a full schema.org validator.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn answerdesk.api:app --app-dir src --port 8080
```
