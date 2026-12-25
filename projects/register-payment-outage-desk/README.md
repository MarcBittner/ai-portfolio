# Checkout through a card payment outage

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://register-payment-outage-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A shop's card processor starts failing during a rush. The line has to keep moving and no
customer may pay twice. This page runs that rush and shows what each safeguard prevents.

**Live demo: [register-payment-outage-desk.demo.tanglement.ai](https://register-payment-outage-desk.demo.tanglement.ai)**

The sales and both card processors are simulated, and the data is invented.

![The result of a rush with nobody charged twice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/register-payment-outage-desk/docs/main.webp)

## Try it

1. The page opens on a finished run with nobody charged twice.
2. Untick **Retry with the same idempotency key**. Some customers are now charged twice. Press a sale marked in red to see the two requests that both took money.
3. Tick it again and untick the box about treating a timeout as "unknown". The backup processor is now used after a timeout, and more customers pay twice.
4. Tick it again and change the limit for releasing goods on an unsettled card. At $0 those customers are asked for cash.
5. Under **A processor error nobody has seen before**, press a sample message or type one, then **Triage this error**.

## What it does

The app is one page with three parts.

| Part | What it does |
|---|---|
| Run the rush | Plays 90 sales on three registers with an outage from minute 8 to minute 20 |
| Follow a sale | Lists the sales hit by the outage, with each request and what the register saw |
| Triage an error | Sorts a processor's error message into not charged, may have charged or declined |

## How the AI is kept honest

The model is used only to read error messages. The sales run is plain rules.

- **With the box ticked, a timeout is unknown.** A sale still unsettled after the retry is not sent to the backup. Goods are released up to the limit, or cash is asked for, and the processor's record is checked after it recovers.
- **With the box ticked, the backup is used only when the first processor did not take the request.** In the simulation that means a refused connection or a request not accepted.
- **The model can only add caution.** The final answer is the rules' answer, or "May have charged" when the model says so.
- **The rules read phrases, not meaning.** They return "Not charged" or "Declined" only for known phrases, and anything else is "May have charged". A message that contains a known phrase but means something else can be misread.

![A double charge opened to show both requests](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/register-payment-outage-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> S[Simulated rush and reconciliation]
  A --> R[Triage rules]
  A -->|optional| M[Model gateway]
  M --> R
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, served by Uvicorn |
| Page | One static HTML page |
| Data | No database. Each run is made from a seed |
| AI | A chat endpoint behind LLM_GATEWAY_URL, not needed to run |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run this from the project folder.

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/uvicorn regpay.api:app --app-dir src --port 8080   # http://localhost:8080
```

Run the tests with .venv/bin/pytest -q. They run 200 seeds at three limits and require no
sale to be charged twice.

## Technical details

- **Privacy:** there is no sign-in and nothing is saved. A typed error message is sent to the model when one is set up, so do not paste real data.
- **Without a model:** the rules answer alone and the page says no usable answer came back.
- **Cash after a lost reply:** if the card turns out to be charged, the reconciliation voids the card charge in the simulation.
- **API:** GET /health, GET /api/samples, POST /api/run and POST /api/triage.
- **Not included:** a real processor, storage on the register for unsent sales, expiry of retry keys, and a void that can fail.
