# Phone payment flow simulator

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ivr-crm-payment-flow-simulator.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When a phone menu takes card payments, a slow or broken system behind it can charge a caller
twice or read out the wrong balance. This app builds a call flow from plain requirements,
breaks the systems behind it on purpose, and shows what the caller hears and pays.

**Live demo: [ivr-crm-payment-flow-simulator.demo.tanglement.ai](https://ivr-crm-payment-flow-simulator.demo.tanglement.ai)**

All callers and accounts are invented. The customer, billing and card systems are stand-ins.

![A test call that charged a caller twice, with the calls behind it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ivr-crm-payment-flow-simulator/docs/main.webp)

## Try it

1. Open the tab **3 Place a test call**. A table compares the two API clients over each scenario.
2. Set **Fault** to slow_payment and **API client** to naive, then press **Place the call**. The card is charged twice, 128.40 dollars each time.
3. Open **4 Diagnose and query**. The page names a duplicate charge and the events that show it. Press **Charges per account** to see two charges.
4. Go back to the call tab, set **API client** to hardened and press **Place the call**. There is one charge.
5. Open **2 Review the flow** and press **Remove the payment idempotency key**. The review reports an error on the payment step.

## Screens

| Screen | What it does |
|---|---|
| **1 Requirements to flow** | Reads requirement text, lists the features found and builds a call flow |
| **2 Review the flow** | Lets you edit the flow as JSON and lists design mistakes |
| **3 Place a test call** | Runs a scripted caller through the flow with a chosen fault and client |
| **4 Diagnose and query** | Names the fault, suggests a fix, and takes SQL queries on that call |
| **5 Eval** | Runs the hand-labelled cases and shows the scores |

## How the AI is kept honest

A model is optional. It can suggest the feature list and word the hand-off note.

- **A suggested feature is taken only from six known names.** When no usable list is found in the reply, the keyword rules are used. The limit: a list of known names that misses a requirement is accepted.
- **A model note must cite an event number from the findings, written as #14.** A note that cites none that way, or cites another number that way, is replaced by fixed text. The limit: the rest of its wording is not checked.
- **The call, the diagnosis and the verdict come from code.** The limit: the faults are the scripted ones, run against stand-in systems, not real ones.
- **The hardened client retries a timed-out payment only with an idempotency key**, a tag that lets the card system recognise a repeat. The limit: the flow must mark the payment step as idempotent, and the key is built from the account number, so a real system would need one per payment.

![The diagnosis of the double charge with the events that show it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ivr-crm-payment-flow-simulator/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Q[Requirements] --> F[Call flow]
  F --> V[Design review]
  F --> C[Test call]
  C --> S[Stand-in systems with faults]
  C --> D[Diagnosis and SQL query]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Page | One static HTML page |
| Query | SQLite, built in memory for one call |
| Model | Optional, through a shared gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and a labelled evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/ivr-crm-payment-flow-simulator
pip install -e ".[dev]"
pytest
PYTHONPATH=src python -m ivr_sim.evaluate
PYTHONPATH=src uvicorn ivr_sim.api:app --port 8080
```

Open http://localhost:8080 in a browser.

## Technical details

- **Scenarios:** healthy, expired token, rate limit, slow payment, renamed billing field and an account number written two ways.
- **Time:** the call runs on a simulated clock. Payment calls time out after 4 seconds, and business hours run from 08:00 to 18:00.
- **Queries:** one SELECT statement, up to 600 characters, with at most 50 rows returned.
- **Privacy:** calls are kept in the server's memory, the last 60 of them. Call ids are numbered in order, so another visitor can read a call by its id. Do not type personal data into an edited flow.
- **Model data:** when ticked, the requirement text or the findings, and the visitor's network address, go to the model gateway.
- **Not included:** a real phone system, customer database or card processor, and sign-in.