# Trading copilot order preview

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://trade-copilot-order-preview.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An assistant that can place trades should show what it understood before anything is sent.
Here you type an order in plain words, code builds a preview with its value and risk
checks, and the page sends it when you confirm.

**Live demo: [trade-copilot-order-preview.demo.tanglement.ai](https://trade-copilot-order-preview.demo.tanglement.ai)**

The stocks, prices and account are invented. No real market is involved.

![An order preview with its risk checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/trade-copilot-order-preview/docs/main.webp)

## Try it

1. Press **Preview order**. The steps appear, then the value, buying power, position and each risk check.
2. Press **Send it 5 times at once**. The result says five requests made one order.
3. Press **Preview order** again, then **Move prices +1.5%**, then **Confirm and send**. It is refused because the price moved.
4. Press the sample `buy 100 NOVA at 51`, then `sell 500 NOVA`, then `buy some NOVA`. The first two fail a risk check and the third asks how many.
5. Press **Edit a record, then replay**, then **Replay the log**. The edited copy fails and the real log matches.

## What it does

| Part | What it does |
|---|---|
| Preview order | Reads the request and shows a computed preview with risk checks |
| Confirm and send | Sends the previewed order into a simulated account |
| Cancel | Cancels a resting limit order and releases what it reserved |
| Break the primary quote feed | Makes a fresh quote time out twice before a backup feed answers |
| Audit log | Chains events such as previews and orders by hash, and can replay the previews |
| Run the eval | Runs 21 labelled cases, with one safeguard switched off if you choose |

## How the AI is kept honest

- **A model order is checked against your words.** It must match the side and instrument found in the message. The limit: either reader can misread a sentence, such as a limit price phrased another way, so read the preview.
- **Sending takes a separate confirm request.** The model returns an order to preview and is given no tool to send it. The limit: there is no login, so anyone who can reach the page can confirm.
- **A repeat of the same preview does not make a second order.** The preview id is the key. The limit: typing the same order again makes a new preview, which can be sent too.
- **A stale preview cannot send a new order.** It expires after five minutes, or when the price or the account changes. The limit: resting orders are not filled or repriced when the market moves.
- **The log can be checked.** Entries are chained by hash and previews are recomputed. The limit: there is no secret key, so a rewritten chain would pass.

![A replay failing on an edited copy of the log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/trade-copilot-order-preview/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Trading session]
  S --> I[Order reader]
  I -->|if configured| M[Model gateway]
  M --> G[Check against the message]
  G -->|accepted| P[Preview and risk checks]
  I -->|no model| R[Rules parser]
  G -->|rejected| R
  R --> P
  S --> L[Hash-chained log]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, uvicorn |
| Preview and checks | Plain Python, money in integer cents |
| Page | One static HTML file with inline script |
| AI | An optional model gateway, called over HTTP |
| State | In memory, kept by session id |
| Tests | pytest and labelled cases |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/trade-copilot-order-preview
pip install -e ".[dev]"
PYTHONPATH=src pytest -q
PYTHONPATH=src python -m orderpreview.evals
PYTHONPATH=src uvicorn orderpreview.api:app --port 8080
```

Then open port 8080 on your machine. Set `LLM_GATEWAY_URL` to use a model. Without it the rules parser reads the orders.

## Technical details

- **Risk checks:** halted stock, order value over $40,000, a limit price more than 5% through the market (rounded down), buying power on a buy and short selling on a sell.
- **Confirm checks, in order:** the preview exists, role, preview hash, repeat, risk result, expiry, price tick, account version.
- **Limits:** 20 requests to the copilot in 60 seconds for a session, and 200 sessions kept. **Reset demo** clears the count. State is lost on restart.
- **Resting sells:** they do not hold shares, so more than one can rest against the same holding.
- **Buying power:** the preview of a stock buy takes off the order value once, but the filled buy lowers the account figure by twice that.
- **Privacy:** no sign-in. With the model switched on, your sentence goes to the gateway with a random id for the tab.
- **Not included:** a real venue, saved state, partial fills and real authentication. The role picker stands in for it.
