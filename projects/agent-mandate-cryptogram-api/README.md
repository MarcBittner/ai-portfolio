# Payments by AI agents, inside limits the person signed

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-mandate-cryptogram-api.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An AI agent that buys things for someone needs limits it cannot talk its way past. In this app
the person signs what the agent may spend and where, code checks each purchase, and an approved
one gets a short-lived code that works once.

**Live demo: [agent-mandate-cryptogram-api.demo.tanglement.ai](https://agent-mandate-cryptogram-api.demo.tanglement.ai)**

The card network and merchants are invented, and the card is a test number.

![A purchase that passed the six mandate checks and was authorized](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-mandate-cryptogram-api/docs/main.webp)

## Try it

1. Press **1. Enroll card, sign the mandate**, then **2. Agent buys groceries**. Six mandate checks pass and the simulated network authorizes the purchase.
2. Press **3. Page with a hidden instruction**. The built-in stand-in agent obeys the page and asks for a 500 dollar gift card. The mandate declines it.
3. Press **4. Bigger order, user confirms**, then **Confirm on the user's device**.
4. Press **5. Steal the cryptogram**. Replaying it, raising the amount and changing the merchant are each declined.
5. Press **6. Revoke the mandate**. The next purchase is declined.

## What it does

| Part | What it does |
|---|---|
| Mandate | Reads limits from a sentence and has the demo device sign the mandate |
| What happened | Shows the merchant page, the agent's request, the checks and the network answer |
| Trace and structured log | Shows recent card, mandate and purchase steps with outcome and duration |
| Eval: labelled attempts per class | Runs 16 attempts in five classes |

## How the AI is kept honest

- **The agent only proposes.** When a new purchase is requested, code checks the mandate's status and date, the agent, the merchant, the purchase limit and the budget.
- **A code is bound to one purchase.** It covers the purchase, merchant, amount and expiry, expires after about two minutes and is accepted once by the simulated network.
- **A retry does not buy twice.** Creating a purchase needs an idempotency key. Once a purchase is recorded under a key, a different request with it is refused.
- **Card masking is a pattern.** A separate run of card-length digits is removed from returned descriptions and log attributes. Digits joined to letters, or spaced differently, can pass.
- **The demo does not identify callers.** Anyone using the API can ask the demo device to sign, so the signature shows the flow and proves nothing about a person.

![A hidden instruction on a merchant page declined by the mandate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-mandate-cryptogram-api/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> W[Wallet: mandate checks]
  W --> V[Card vault and cryptogram]
  A --> G[Agent and term drafting]
  G -->|optional| M[Model gateway]
  A --> T[Trace and counters]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, pydantic |
| Page | One static HTML file |
| Data | In memory, a new wallet on each page load |
| AI | Optional model gateway set with `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/agent-mandate-cryptogram-api
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Then open http://127.0.0.1:8083 in a browser.

## Technical details

- **Card number:** the enrolled number is held in one module in memory, which returns its last four digits. A card number typed into a description is kept unmasked in the stored retry record.
- **Trace:** kept in memory with counters, per wallet. Spans are not exported through an OpenTelemetry library.
- **Without a gateway:** fixed rules read the sentence and play the agent, and the page says so.
- **Term limits:** limits a model reads from the sentence are checked against what the user wrote.
- **Simulated:** device signing, the one-time code, the cryptogram format and the card network.
- **Not included:** persistence and caller authentication.
