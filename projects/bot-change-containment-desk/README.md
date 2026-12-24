# Bot Change Containment Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bot-change-containment-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A support chatbot looks better when fewer customers reach a person. But some of those customers
simply gave up. This desk replays test conversations against the live bot and a proposed change,
counts who was really helped, and says whether the change may go live.

**Live demo: [bot-change-containment-desk-demo.tanglement.dev](https://bot-change-containment-desk-demo.tanglement.dev)**

The screens are in Spanish. The shipping bot, customers, tracking numbers and prices are invented.

![The decision screen blocking a draft that raises containment](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bot-change-containment-desk/docs/screenshot.png)

## Try it

1. Open **Decisión**. The draft raises dashboard containment from 50% to 61%, yet four rules block it. The bot resolved only one more, and three more customers left without a solution. The open conversation shows a customer asking about lithium batteries.
2. Under **Qué cambio tiene la culpa**, press **Deshacer** beside **Umbral de confianza**. That change made four conversations worse. One rule still blocks.
3. Press **Deshacer** beside **Cancelar una guía: respuesta**. It promised a refund in 24 hours, and the policy says 5 working days. The title changes to **v15 se puede publicar**.
4. Open **Diseño** and press **Proponer frases** for **Cobro por sobrepeso**. Each phrase shows what it fixes or breaks. Press **Agregar** on the first.
5. Return to **Decisión** and press **Publicar v15**. In **Versiones**, **Volver a v14** puts the old bot back at once and keeps v15 as your draft.

## Screens

| Screen | What it does |
|---|---|
| Decisión | Verdict, real and false containment, the change to blame, both conversations side by side, rules and costs |
| Diseño | Topics, example phrases, data to collect, replies, policy facts, thresholds and alert words |
| Conversaciones | The test set. Paste your own audited conversations, mark critical ones, download them |
| Probar | Chat with the live bot and the draft at once, then save the chat as a test |
| Versiones | Published versions, rollback, release notes in Markdown and the design as JSON |

## How the AI is kept honest

- **The model only proposes phrases.** Code adds each one alone to the draft and replays the test set. A phrase that makes any conversation worse is refused, with the reason.
- **The model never sees the test set.** It receives the topic name, its current phrases and the other topic names. Code also refuses near copies of a test conversation, numbers and email addresses.
- **The bot does not use a model to decide.** It compares a message with example phrases and shows the score, the closest phrase and the shared words for every turn.
- **Replies cannot invent terms.** A number, a period or a listed promise word in a changed reply must appear in that topic's policy facts, or publishing is blocked.
- **It works without a model.** A synonym glossary writes the phrases instead, the same checks run, and the screen says which of the two you are reading.

![Two versions of the bot answering the same customer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bot-change-containment-desk/docs/detail.png)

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
| Storage | The visitor's browser. The server keeps nothing |
| AI | Any OpenAI-compatible endpoint, optional |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
(cd web && npm ci && npm run build && npm test)
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
export LLM_GATEWAY_URL=...   # optional
python -m uvicorn botdesk.main:app --port 8080
```

## Technical details

- **Simulated customer:** each case holds what the customer says, in order, and the data they have. The customer answers what this version of the bot asks, and leaves when there is no other way left to say it. Old transcripts replayed word for word would not react to a changed bot.
- **Blame:** the desk undoes each change alone, and also applies each change alone. The second test finds two changes that break the same conversation.
- **Rules:** critical cases, false containment, other conversations that get worse, monthly cost, promises, copied phrases and missing evidence. The server checks them again on publish and answers 409 if one fails.
- **Cost:** you set the price of a transfer, a false containment and a late or misrouted one, and the monthly volume per topic. The advice follows your numbers.
- **Privacy:** emails and ten-digit phone numbers are hidden in pasted conversations. Names are not. The server calculates and stores nothing. The draft survives a server restart.
- **Limits:** 120 conversations, 16 topics and 60 model calls per hour for all visitors. The sample has 38 conversations, so read the counts as cases, not as statistics.
- **Model settings:** `LLM_MODEL` and `LLM_API_KEY` are optional.
- **Not included:** sign-in, a connection to a real chat channel, live carrier data and customer satisfaction scores. **Publicar** changes the version in this demo only.
