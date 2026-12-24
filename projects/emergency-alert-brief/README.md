# Emergency Alert Brief

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://emergency-alert-brief.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A 911 call-taker can get a crash report, a watch alert and a text about the same accident within
a minute, and has to piece them together while someone waits. This app joins them into one card:
where, what happened, who to send, what to ask first, and where each fact came from.

**Live demo: [emergency-alert-brief.demo.tanglement.ai](https://emergency-alert-brief.demo.tanglement.ai)**

All alerts, places and people are invented. This is a demo, not a dispatch tool.

![The incident queue beside the card of a crash built from three alerts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/emergency-alert-brief/docs/main.webp)

## Try it

1. Open the page. The top line says 11 alerts became 7 incidents, and the first card is a crash at **Ferry Rd at 4th Ave**, built from 3 alerts.
2. Click the last incident in the queue, unknown with **no street address**. The text says a car went in the creek. The text rules miss that, so **Ask first** starts with **What happened?**
3. Press **Read the messages with AI** and wait up to 45 seconds. **What the AI read** lists the facts that passed the check, and **Stopped by the check** lists the rest with a reason. If no model answers, the page says so.
4. In the box at the top, type `3 people hurt, smoke from the engine`, leave the crash selected in the list beside it and press **Send text**. The crash card now has 4 alerts and asks whether it is 2 or 3 people.

## What it does

| Part | What it does |
|---|---|
| Incident queue | One line per incident, most urgent first |
| Ask first | Questions for what is missing or contradictory |
| Facts and where each came from | Each fact with the words or device data behind it |
| Alerts joined | The original messages, unchanged |
| Send text | Adds your own message near an incident |
| Does each step earn its place? | The same alerts replayed with each step switched on |

## How the AI is kept honest

- **An AI fact must quote the message.** If the quoted words are not in the message, the fact is dropped. The limit: this does not prove the words support the fact. In a test, the quote `old bridge` passed as evidence of a fire.
- **A quote that is denied is stopped.** When the message says `no fire` and the AI quotes `fire`, the fact is dropped with the reason. The limit: code looks at the quote and the three words before it, so a fire backed by another quote, or a longer denial, gets through.
- **AI facts do not change the card.** They are listed below it. Who to send, what to ask and the urgency come from device data and text rules. The limit: the call-taker has to act on an AI fact by hand.
- **Alerts join when place, time and type fit.** They must be within 3 minutes and 75 to 300 meters, depending on accuracy. A fire and a chest pain call in one building stay apart. The limit: two separate crashes 50 meters apart would be joined.
- **It works without a model.** The queue and the cards use no AI. The limit: text the rules do not know, such as the car in the creek, stays unread.

![An AI reading: each fact with the words of the message it comes from](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/emergency-alert-brief/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  A[Device alerts and texts] --> R[Text rules]
  A --> D[Device data]
  R --> G[Join by place, time and type]
  D --> G
  G --> C[Incident card]
  C -->|button| M[Language model]
  M -->|facts with quotes| K[Check against the messages]
  K --> L[AI list under the card]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22, using `node:http` |
| Page | TypeScript and plain HTML, no front-end framework |
| Model | A chat completions endpoint set by `LLM_GATEWAY_URL` |
| Tests | `node:test`, 8 tests, and a replay of labelled alerts |

## Run it

Needs Node 22.

```bash
export LLM_GATEWAY_URL=...   # optional
npm ci
npm run build
npm test
npm run eval
npm start   # http://localhost:8080
```

## Technical details

- **Privacy:** texts you add stay in your page and are gone on reload. They go to the server to build the cards, and to the model when you press the button.
- **Measured effect:** on the 11 sample alerts, joining and reading cut the cards from 11 to 7 and the open questions from 35 to 11. It found 20 of 21 labelled facts, with no wrong fact and no wrong join.
- **What that means:** the alerts were written for this demo, so the numbers show what each step changes. They say nothing about real calls.
- **Limits:** up to 10 added texts of 300 characters each. The model call sends no key and stops after 45 seconds.
- **Tests:** joining, denials, the check on AI facts, the replay, and the server without a model.
- **Not included:** real device feeds, maps, sign-in and a link to a dispatch system.
