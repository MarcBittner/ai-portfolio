# Agent checkout trust desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-checkout-trust.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A shopping agent asks a shop to check out. Code, not the model, answers approve, step up or deny.

**Live demo: [agent-checkout-trust.demo.tanglement.ai](https://agent-checkout-trust.demo.tanglement.ai)**

The shop, shoppers and data are invented. No model is called; the agent is scripted.

## Try it

Press **Start the guided tour**, or:

1. Send **Returning member**: approved at the member price with no sign-in.
2. Send **Limit edited in the token**: the signature no longer matches.
3. Mark **Used-token store** down and set it to fail open, then run all cases. The row in red is what that costs.
4. Press **Write the two records**.

## What it does

| Part | What it does |
|---|---|
| Hook points | Where your code can sit for three agent runtimes. A simplified planning model |
| Token | RS256 JWT with a published key; issuer, merchant, expiry, session, one use, spending limit |
| Loyalty without login | A signed tier gives the member price and a reserved unit |
| Outages | Fail open or closed for each of four services |
| Threat cases | Twelve requests, each decided with all services up and with your settings |
| Records | Two architecture decision records written from the choices |

The issuer is part of the demo and its key is made at start. There is no real wallet, payment or vendor connection.
The used-token store holds no state between requests: the repeat case marks its token as used.

## Run it

```bash
pip install -e ".[dev]"
uvicorn trustdesk.api:app --reload
pytest -q
```
