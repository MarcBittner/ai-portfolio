# Town Holdout Revenue Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://town-holdout-revenue-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A local media company sells cheap listings and promoted events to small businesses, who sign up
by themselves. A product change can double signups and still lose money. This desk compares test
towns with matched towns that went without, and says which changes to ship, where, and which to stop.

**Live demo: [town-holdout-revenue-desk-demo.tanglement.dev](https://town-holdout-revenue-desk-demo.tanglement.dev)**

All towns, businesses, prices and results are invented.

![Five product changes with signups, money kept and the call for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/town-holdout-revenue-desk/docs/screenshot.png)

## Try it

1. Read the first row. **First month for $9** brought 193% more new buyers, yet its best estimate is a loss of $207k a year. The call is **Keep testing**, and it already loses money where the newsletter is full.
2. Press **Go to the unclear answers**, then **Read 20 unclear answers**. The split by buyer opens. The call becomes **Ship part of it**: only in towns with room, and not to buyers who want to fill one date. Press **Approve this call**.
3. Click **Listing and event bundle for $49**. There is no call, because about 183 refunds are missing. Press **Load the November refunds**. The call becomes **Stop it**, a loss of $1.07M a year.
4. Click **AI writes the event from a flyer photo**. Under **House rules**, raise its running cost from 4 to 200. **Ship it everywhere** turns into **Stop it**.
5. Press **Check your own test**, then **Fill in a small example** and **Check this test**. Seven small pairs load, which you can check by hand.

## What it does

| Part | What it does |
|---|---|
| Changes under test | Signups beside money kept, with its likely range and the call |
| From signups to money kept | Splits the result into new buyers, businesses already paying, other products, refunds, fees and running cost |
| Where it makes money, and for whom | Compares towns with room and full newsletters, and buyers by the job they wanted done |
| Try your own rollout | Prices the towns and buyers you pick |
| Can the billing be trusted? | Finds missing refunds, a leaked offer and a half-billed month, and takes a late file |
| Note for the team | Writes the decision, the reasons and how many towns to hold back |

## How the AI is kept honest

- **It reads words, not money.** A language model only sorts checkout answers into three jobs: fill a date, get steady calls, or tell the town something changed. It never sees towns, test groups or sales.
- **It must quote the buyer.** A reading is dropped when its quoted words are not in the answer, or when the wording rules point to another job. Those answers are left to you.
- **It cannot make the call.** The call is plain code. The split by buyer stays shut until at most 15% of the money comes from unread answers.
- **It works without a model.** Wording rules take over when no model answers, and the screen says which one read the answers.

The billing gets the same care. A missing stretch of refunds stops the call, and a pair is left out when its holdout town was charged the offer price.

![The narrower rollout after the answers are read, with the reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/town-holdout-revenue-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Towns, billing, checkout answers] --> C[File checks]
  C --> E[Holdout engine in the browser]
  H[House rules] --> E
  E --> S[React screen: calls, reasons, note]
  S -->|unclear answers only| R[FastAPI reader]
  R --> M[Language model or wording rules]
  M --> K[Quote and job checks] --> E
```

## Stack

| Layer | Choice |
|---|---|
| Screen and engine | TypeScript, React 18, built with Vite |
| Server | Python 3.11, FastAPI, httpx: built files, `/health` and the answer reader |
| AI | Any OpenAI-compatible endpoint set in `LLM_GATEWAY_URL` |
| Storage | The browser's local storage |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Docker.

```bash
docker build -t town-holdout-revenue-desk .
docker run -p 8080:8080 town-holdout-revenue-desk
```

Open <http://localhost:8080>. Add `-e LLM_GATEWAY_URL=...` to use a model. Tests, with Node 22:

```bash
cd web && npm ci && npm test
```

## Technical details

- **Yearly figure:** test months once, the last one repeated for the rest of the year, less twelve average months from before the test.
- **Range:** a paired t interval over town pairs, 90% by default. With both splits in use, the parts share the error, so each needs a 98% range. A test runs 100 changes that do nothing and fails if more than 12 ship.
- **Your own data:** three CSV files, read in the browser and gone when you close the page. Only the wording of unclear answers goes to the server, when you press the button. It stores nothing.
- **Limits:** the test towns stand for the whole network. The last month may not last. Asking every week and stopping at the first win makes luck more likely. A split by buyer shows whose money moved, not what a narrower offer would do, so the note keeps one town in ten out.
- **Not included:** a link to a payment provider, sign-in, a shared view.
