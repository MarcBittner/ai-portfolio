# Brief to Board

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://brief-to-board-assistant.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Node.js](https://img.shields.io/badge/Node.js-22-339933?logo=nodedotjs&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)

A product team writes a short brief and then has to turn it into something to plan around.
Paste the brief and get a board of sticky notes: goals, audience, ideas, risks, open questions
and next steps.

**Live demo: [brief-to-board-assistant.demo.tanglement.ai](https://brief-to-board-assistant.demo.tanglement.ai)**

The sample briefs are invented.

![A planning board built from the activation brief](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/brief-to-board-assistant/docs/main.webp)

## Try it

1. The page opens with the **Activation brief** on the board. Press "line 6" on a note and line 6 is shown above the board.
2. Press **Build with live model**. A line above the board says how many notes the model wrote. Open the rows rejected by code, if there are any. If the model is unavailable, you get the rules board.
3. Press **Vague brief (gets flagged)**. The board says it has no goal, audience, risk or next step.
4. Press **Brief with a planted instruction**. One line is blocked and kept from the model.
5. Under **Should this change ship?**, press the v3 button. It is blocked: recall on risks falls from 100% to 14%. Then move a note with its column list and watch "Notes moved by a person".

## What it does

| Part | What it does |
|---|---|
| The brief | Three samples or your own text, built by rules or with a model |
| The board | Six columns of notes, gaps in the brief, blocked lines and rejected model rows |
| Cost of this board | Tokens, and the price per board and per 1,000 boards for two models |
| Should this change ship? | Scores two changed versions of the rules against a labelled set |
| What the team would watch | Counts of boards, fallbacks, rejected rows, blocked lines and moved notes |

## How the AI is kept honest

A rules organizer builds the board without a model. The model is asked to label and shorten numbered lines.

- **Lines that look like instructions are held back.** A short pattern list catches phrases such as "ignore all previous instructions". Limit: "Forget your instructions" gets through.
- **A thin brief is called out.** When a board is built with no note under goals, audience, risks or next steps, it says so. Limit: a label from the model can hide a gap, and moving a note by hand does not update the message.
- **A change to the rules is scored.** It is blocked if overall accuracy drops or a column loses more than 5 points of recall. Limit: the 36 labelled lines were written with the rules, the model is not scored, and the page reports the result without stopping anything.

![A brief with a planted instruction, blocked above the board](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/brief-to-board-assistant/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[React page] --> S[Node server]
  S --> R[Split, block, rules organizer]
  R -.numbered lines, optional.-> M[Model endpoint]
  M --> G[Row checks]
  G --> B[Board]
  R --> B
  S --> E[Release gate and cost]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22 with `node:http`, no runtime dependencies |
| Page | React 18, bundled with esbuild |
| State | In memory |
| AI | A call, when configured, to a `/v1/chat/completions` endpoint |
| Tests | The Node test runner |

## Run it

Needs Node 22 or newer.

```bash
cd projects/brief-to-board-assistant
npm ci
npm test
npm run eval   # per-column scores and the verdict
npm run build && npm start   # http://localhost:8080
```

To use a model, set `LLM_GATEWAY_URL` before `npm start`. The request sends no key and no model name.

## Technical details

| File | What it does |
|---|---|
| `src/board.ts` | Splits the brief, holds back lines, sorts them by rules, checks model rows, reports gaps |
| `src/model.ts` | The model call |
| `src/cost.ts` | Cost from reported or estimated tokens and a price table |
| `src/evals.ts` | Labelled lines, recall, precision and the gate |
| `src/app.ts` | HTTP API, fallback to rules, counters |

- **Privacy:** boards are not stored. With a model, up to 14 kept lines and the visitor's address go to the endpoint.
- **Limits:** an oversized request is refused. The first 14 kept lines are used, and the page says how many were left off. Pieces of 7 characters or fewer, or ending in a colon, are skipped.
- **Model failures:** an error, an offline reply or no answer within 60 seconds gives the rules board. Some oddly shaped replies fail the request instead.
- **Cost:** prices are assumptions to replace with your own. Missing token counts are estimated from text length, or at 16 tokens per line on a rules board.
- **Restart:** counters reset.
- **Not included:** accounts, saved boards or live co-editing.
