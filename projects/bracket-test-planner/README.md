# Bracket Test Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bracket-test-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team prints small metal brackets and breaks them on a test bench. Each test costs money. Which
bracket should be tested next, and can the model's score be trusted?

**Live demo: [bracket-test-planner.demo.tanglement.ai](https://bracket-test-planner.demo.tanglement.ai)**

All brackets and results are made up, from fixed seeds. There is no language model.

## Try it

1. Read the two maps: what the model guesses, and how unsure it is.
2. Press **Test** on a bracket, or let a rule spend the rest of the budget.
3. Press **Run the repeats**: 200 runs per rule, from different first prints.
4. Press **Score with a random split**, then **Split by batch instead**.
5. Press **Write the note**, then **Copy**.

## How it works

- A Gaussian process over four shape measures, in plain Python (`src/bracket_planner/engine.py`).
- Three rules: highest guess, widest band, and guess plus 1.5 standard deviations.
- The score check holds out random rows, then whole print batches, then compares both with new batches.

## Limits

Invented strength formula, one load direction, fixed model settings chosen for this data.

## Run

```
pip install -e ".[dev]" && pytest && uvicorn bracket_planner.api:app
```
