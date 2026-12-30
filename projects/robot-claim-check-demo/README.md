# Robot claim check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://robot-claim-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A first pass of technical diligence on a robotics company: does its own trial log carry
the numbers on its slides? Put in the counts, get a verdict per claim and a memo draft.

**Live demo: [robot-claim-check.demo.tanglement.ai](https://robot-claim-check.demo.tanglement.ai)**

Both example companies and all their numbers are invented.

## Try it

Press **Take the tour**, or pick a company and press **Check the claims**. Then change the counts.

## What it checks

| Claim | Evidence | Test |
| --- | --- | --- |
| Pick success rate | successes, picks, runs left out | left-out runs count as failures; 95% Wilson range against the claim |
| Works on new objects | counts for seen and never-seen objects | only the never-seen objects are judged |
| Control loop time | measured cycle times | 99% of cycles inside the budget, Wilson range |
| Autonomy | hours logged, times a person stepped in | exact 95% Poisson range for the hourly rate |

Supported: the whole range is on the good side. Contradicted: the whole range is on the bad
side. Otherwise: not shown.

It assumes independent trials and the counts as entered. It does not judge the market, the
team, or whether the test setup matches a customer's floor. No model is called.

## Run it

```bash
pip install -e ".[dev]"
pytest
uvicorn claimcheck.api:app --port 8080
```
