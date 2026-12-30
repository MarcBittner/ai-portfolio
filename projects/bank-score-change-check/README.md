# Score change check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bank-score-change-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A lender of small short-term loans scores people from their bank transactions. This page runs
the before-and-after check for a change to that score, before the change decides anything.

**Live demo: [bank-score-change-check.demo.tanglement.ai](https://bank-score-change-check.demo.tanglement.ai)**

Every applicant, transaction and group is made up.

## Try it

1. Press **Start the guided tour**, or go on without it.
2. Tick **Overdraft days after the request** and press **Check this change**: it ranks far better and is held, because it reads the future.
3. Tick only **Home area income index**: it ranks better and fails the group check.
4. Tick the four bank inputs (days under $50, pay swing, days since pay, loans repaid): all five checks pass. Release it, then roll it back.
5. Open an applicant to see both scores and the reason worded for the member, a lender and legal.

## How it works

- Features are computed from each invented bank feed; all but one stop the day before the request.
- A logistic regression in plain Python, fitted on months 1 to 8 (funded loans only) and tested on months 9 to 12.
- The five checks are limits in code: no later data, AUC up at least 0.010, fewer bad loans at the same approval rate, score PSI 0.100 or less, group approval ratio 0.80 or more.
- The release call runs the checks again on the server.

## Limits

The data is generated, so the effects shown are ones the generator put there. There is no deep
model here, no reject inference and no real member decision. Release is remembered only in your browser.

## Run it

```bash
pip install -e ".[dev]" && pytest -q
uvicorn scorecheck.app:app --port 8080
```
