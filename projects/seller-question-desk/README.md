# Seller question desk

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Not every question a seller asks needs an agent. This desk sends each one to a database query, a
search of the account notes, or an agent whose write waits for approval, and prices the choice for
the whole sales team.

**Live demo: [seller-question-desk-demo.tanglement.dev](https://seller-question-desk-demo.tanglement.dev)**

The accounts, notes, prices and usage history are invented. No AI model is called: answers are put
together from the retrieved lines, and tokens are estimated at 4 characters each.

## Try it

1. Press **Guided tour**, or go on by hand.
2. As the SMB seller, ask when Fernway Bakeries renews: one SQL query, no tokens.
3. Ask what concerns they raised: the notes are searched and each line is cited.
4. Pick Vantor Freight Terminals: refused, because the account is outside the seller's segment.
5. As the strategic seller, log a follow-up task there, then approve it.
6. Pick the large model and watch the monthly cost go over budget.

## How it decides

| Part | Rule |
|---|---|
| Route | Word patterns: a change request goes to the agent, a free-text question to search, a stored field to SQL |
| Access | The segment filter is inside the query; the discount floor column is read for managers only |
| Search | Notes cut into pieces of a chosen size, ranked by BM25 |
| Write | The server rebuilds the proposal at approval and refuses an id that does not match |
| Cost | Tokens per route measured on the test questions, times volume, times the model's price |

**Limits.** The routing rules are word patterns and miss questions worded another way; the page
shows two such misses. The role is picked on the page, so this shows the filtering, not sign-in.

## Run it

```bash
pip install -e '.[dev]'
pytest
uvicorn askdesk.api:app --port 8080
```
