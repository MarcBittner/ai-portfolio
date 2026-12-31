# Model check desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://model-check.demo.tanglement.ai)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

Before a project team acts on a model's predictions it needs to know how far off they are and
whether the stated uncertainty can be believed. This page works that through on made-up data.

**Live demo: [model-check.demo.tanglement.ai](https://model-check.demo.tanglement.ai)**

Every number comes from a small seeded generator. Items are only numbers.

## Try it

1. Keep **Project A** and **v2**. Read the average error beside the simple guess, then the share inside the range.
2. Change the model version. The dots, the errors and the range verdicts change.
3. Under "Rows left out", put back a row recorded in another unit. The average error jumps.
4. Download the summary for a colleague.

## What it does

- Three projects, each with its own made-up past data and later measurements.
- Three model versions: ridge regression, random forest, boosted trees (scikit-learn).
- Each prediction has a stated 80 percent range. The share of measured values inside it is compared
  with 80 percent through a central 95 percent binomial interval, overall and per group.
- A simple baseline (the group's past average) and a fixed benchmark set of 120 items.
- Data set rules in SQL (SQLite): missing measurement, different unit, duplicate. A row can be put back
  and is counted as recorded.
- No state on the server: each visitor's choice travels in the request.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn modelcheck.api:app --port 8080
```

## Limits

The data is invented, so the figures say nothing about any real model. With a few dozen rows per group
the range check only sees large gaps.
