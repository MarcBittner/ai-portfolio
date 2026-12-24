# Bot Change Containment Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bot-change-containment-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A support chatbot looks better when fewer customers reach a person. But some of those customers
just gave up. This desk replays test conversations against the live bot and a proposed change,
counts who was really helped and says whether the change may go live.

**Live demo: [bot-change-containment-desk-demo.tanglement.dev](https://bot-change-containment-desk-demo.tanglement.dev)**

The screens are in Spanish. The shipping bot, customers, tracking numbers and prices are invented.

![The decision screen blocking a draft that raises containment](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bot-change-containment-desk/docs/screenshot.png)

## Try it

1. Open **Decisión**. The draft raises dashboard containment from 50% to 58%, yet four rules block it. The bot resolved only one more, and two more customers left without a solution. The open conversation shows the draft offering rates to a customer who asked if lithium batteries can be shipped.
2. Press the blue button **Deshacer** «Umbral de confianza». That change made three conversations worse, one of them critical. One rule still blocks.
3. Press the blue button again, now **Deshacer** «Cancelar una guía: respuesta». It promised a refund in 24 hours, and the policy says 5 working days. The title changes to "v15 se puede publicar".
4. Open **Diseño**, topic **Cobro por sobrepeso**, and press **Proponer frases**. Each phrase shows what it fixes or breaks. Press **Agregar** on the first.
5. Return to **Decisión** and press **Publicar** v15. In **Versiones**, **Volver a** v14 puts the old bot back at once and keeps v15 as your draft.

## Screens

| Screen | What it does |
|---|---|
| Decisión | Verdict, real and false containment, the change to blame, both conversations, rules and costs |
| Diseño | Topics, phrases, data to collect, replies, policy facts, thresholds and alert words |
| Conversaciones | The test set. Paste your own, mark critical ones, download them |
| Probar | Chat with the live bot and the draft at once, then save the chat as a test |
| Versiones | Published versions, rollback, release notes in Markdown and the design as JSON |

## How the AI is kept honest

- **The model only proposes phrases.** Code adds each one alone to the draft and replays the test set. A phrase that makes a conversation worse is refused, with the reason. The limit: the test set is not real traffic.
- **The model is not sent the test set.** It receives the topic name, its current phrases and the other topic names. Code also refuses near copies of a test conversation, numbers and email addresses.
- **The bot decides without a model.** It compares a message with example phrases and shows the score, the closest phrase and the shared words. The limit: it matches words, not meaning.
- **A reply with an unbacked figure or deadline is blocked.** Numbers with their unit, and a list of promise words, must appear in that topic's policy facts. The limit: a promise in other words, such as "we return the money", passes.
- **It works without a model.** A synonym glossary writes the phrases instead, the same checks run, and the screen says which of the two you are reading. The glossary covers common words only.

![The draft after the two changes are undone and a phrase is added: it may be published](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bot-change-containment-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React screens and saved draft] -->|both designs and test set| A[FastAPI]
  A --> S[Simulated customer]
  S <--> D[Dialogue engine and phrase scorer]
  S --> G[Publishing rules and blame per change]
  G --> B
  A -->|topic and phrases only| M[Model or synonym glossary]
  M --> C[Phrase checks] --> S
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, httpx |
| Screens | TypeScript, React 18, Vite |
| Storage | The visitor's browser, not the server |
| AI | Any OpenAI-compatible endpoint, optional |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd web
npm ci && npm run build && npm test
cd ..
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m uvicorn botdesk.main:app --port 8080
```

Open `http://localhost:8080`. To use a model, set `LLM_GATEWAY_URL` to an OpenAI-compatible address before the last command.

## Technical details

- **Simulated customer:** each case holds what the customer says, in order, and the data they have. The customer answers what the bot asks, and leaves when out of words. A customer who says the number is missing goes to a person at once.
- **Blame:** each change is undone alone, and also applied alone.
- **Rules:** critical cases, false containment, other conversations that get worse, monthly cost, promises, copied phrases and missing evidence. The server checks them again on publish and answers 409 if one fails.
- **Cost:** you set the price of each ending and the monthly volume per topic.
- **Privacy:** emails and ten-digit phone numbers are hidden in pasted conversations. Names are not. The server stores nothing.
- **Limits:** 120 conversations, 16 topics and 60 model calls per hour for all visitors. The sample is 38 cases, not a statistic.
- **Model settings:** `LLM_MODEL` and `LLM_API_KEY` are optional. After 20 seconds without an answer the glossary takes over.
- **Not included:** sign-in, a real chat channel, live carrier data and satisfaction scores. **Publicar** changes this demo only.
