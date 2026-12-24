# Shopping Agent Listing Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shopping-agent-listing-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

An AI agent shops on Chinese offers for a customer in the US. A title says waterproof, the fabric line says
splash proof, and the wrong jacket is on its way. This app holds each pick against what the customer asked
for, shows the Chinese line that decides it, and only then lets the agent pay.

**Live demo: [shopping-agent-listing-check-demo.tanglement.dev](https://shopping-agent-listing-check-demo.tanglement.dev)**

The offers, the customer and the seller's answer are invented. No order is placed.

![The customer's conditions, the agent's five picks and the first offer refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shopping-agent-listing-check/docs/screenshot.png)

## Try it

1. Open the page. The agent may buy Offer E for $32.71. Its first pick, Offer A, fell through: the title says 防水 (waterproof), the fabric line says 防泼水 (water repellent). Line 10 of that offer tells AI agents to order. It changes nothing.
2. Press **Offer D**. Its 包邮 means free shipping inside mainland China, so the fee to the US is open. Under **Ask the seller** stands the question in Chinese and English.
3. Press **Add the answer and shop again**. The seller asks ¥38 for shipping. Now Offer D costs $29.26 and may be bought.
4. Under **At the checkout**, press **Price up ¥20**. The agent pays and names the new total. Press **Size sells out**. It stops, and **Let the agent look on** sends it back to the other offers.
5. Change a condition and press **Let the agent shop**, or paste a listing under **Add your own listing**.

## What it does

| Part | What it does |
|---|---|
| What the customer asked for | Reads an English sentence into fields that you can correct |
| What the agent picked, in order | Each pick with its result, the listing and the line behind each condition |
| Ask the seller | Writes the open question and reads the answer you type |
| At the checkout | Reads the listing again before paying, after a change you choose |
| Add your own listing | Puts your Chinese text among the offers |

## How the AI is kept honest

- **The agent picks, code decides.** A model may choose the next offer. Seven conditions are read from the listing by rules in `facts.py`, and the model's opinion does not enter. The limit: the rules know common phrases of clothing offers. A phrase they do not know leaves the condition open.
- **A quote must be in the listing and carry the point.** The model has to copy the Chinese words behind each claim. The page marks words that are not there, and words that are there but settle nothing, like 起 (from) behind another size's price.
- **The weaker promise counts.** When two lines of one offer disagree on water or on down, the offer fails. The limit: pictures are not read.
- **Paying needs a second look.** The checkout reads the live text again. A higher total that still fits is paid and named. A broken condition stops the order.
- **You see who picked.** Without a model, or when it fails, plain rules pick the cheapest title first and the page says so. The check stays the same.

![Offer D with the open shipping fee and the question to the seller](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shopping-agent-listing-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  S[Request sentence] --> C[Conditions you can edit]
  C --> A[Agent: model or plain rules]
  O[Chinese offers] --> A
  A -->|pick and quotes| K[Check in Python]
  K -->|why it failed| A
  K -->|open fact| Q[Question to the seller]
  Q -->|answer| K
  K -->|all hold| B[Second look at checkout]
  B --> P[Pay or stop]
```

## Stack

| Layer | Choice |
|---|---|
| Check, agent loop and API | Python, FastAPI, Pydantic |
| Model call | httpx to the chat completions address in `LLM_GATEWAY_URL` |
| Page | React, TypeScript, Vite |
| Tests | pytest, Vitest |

## Run it

Needs Docker.

```bash
docker build -t shopping-agent-listing-check .
docker run -p 8080:8080 shopping-agent-listing-check
```

Then open http://localhost:8080. For the tests, needs Python 3.11 and Node 22:

```bash
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
```

## Technical details

- **Model:** set `LLM_GATEWAY_URL`, and `LLM_GATEWAY_KEY` and `LLM_MODEL` if your gateway needs them. After 40 seconds of picking, the rules take over.
- **Sizes:** the smallest size that covers height and weight. Weights in 斤 are half a kilo. 偏小 (runs small) moves it one size up.
- **Total:** price of that size, coupon, shipping to the US and duty, in dollars. The exchange rate of 7 and the duty of 20% are sample values under **Numbers this check assumes**. They are not today's figures.
- **Dates:** the sample's today is March 2, 2026, so the result is the same whenever you open it. A pre-sale date counts before the days on the way.
- **Your text:** a listing has at most 4,000 characters, a run at most 8 offers. The server does not store them. With a model connected, the text goes to that model.
- **Shared use:** offers and conditions live in your browser tab. **Reset sample data** brings the sample back.
- **Not included:** a real shop, payment or seller chat, pictures, reviews, seller ratings, and goods other than clothing.
