# One product line, from site visit to release

[![Live demo](https://img.shields.io/badge/live_demo-off-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/field-product-line-desk)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node](https://img.shields.io/badge/Node-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A product engineer serving a public sector customer has to keep track of what end users did, what was
promised, who may decide and what blocks the next stage. This page puts those on one screen.

**Live demo: [github.com/MarcBittner/ai-portfolio/tree/main/projects/field-product-line-desk](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/field-product-line-desk)**

This project has no live demo today, so that link is this folder. The product and all data are invented.

![The backlog sequenced inside commitments](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/field-product-line-desk/docs/main.webp)

## Try it

Start it (see Run it) and open http://localhost:8080.

1. Press **Draft backlog item (local, no network)**. A new item appears that cites the note as its source.
2. Press **Buyer signs ATO**. The page refuses and says who decides what.
3. Set **Capacity per iteration** to 3 and press **Re-sequence**. Commitments that no longer fit are named. Set it back to 8 and press it again.
4. Press **Advance stage**: two items rest on the buyer's word alone. Press **Stop** on PL-5 and PL-6, then **Advance stage**.
5. Keep advancing to production. On the way, press **Run evaluation disconnected**, both buttons that read "Authorizing official signs" and **Package for Delivery**.

ATO and ATC are the two approvals the page asks for: an authority to operate and an approval to connect.

## What it does

| Part | What it does |
|---|---|
| Visit notes | Three invented observations, plus the ones you add |
| Roles | End user, mission owner, buyer and authorizing official, each with what they decide |
| Backlog | Items with who asked, the source note, points and due iteration |
| Stages | Concept to iteration, with the reasons the next stage is blocked |
| Views | The same backlog for product, growth, delivery and engineering heads |
| BACKLOG.md | The plan written out as a text file to copy |

## Why it is built this way

- **An approval is recorded when the request names the authorizing official.** Other roles are refused with what they decide. There is no sign-in, so the role is only what the request says.
- **The stage button checks the gate first.** It moves on when the gate lists no reason. The browser holds the desk and sends it with each action, so an edited request can set any stage.
- **Dated commitments are sequenced first.** Prerequisites take the earliest due date of what needs them, then value per point decides. It is a simple greedy plan, not a best possible one.
- **A model can write a title, nothing else.** Role, points and value come from keyword rules on the note. When the model cannot be reached, the local title is used and the message says so.

![The next stage blocked with its reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/field-product-line-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page holds the desk] -->|desk and action| S[Node server]
  S --> C[Sequencing, roles and gates]
  S -->|optional title| M[Model gateway]
  S -->|new desk| P
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript run directly by Node, `node:http`, no runtime packages |
| Page | One page with a small script |
| Data | An invented desk held by the browser |
| Tests | The Node test runner |

## Run it

Tested with Node 22.24; `package.json` asks for 22.18 or newer. No keys and no database. From this folder:

```bash
npm install
npm run typecheck && npm test
npm start   # http://localhost:8080
```

To let a model write titles, set `LLM_GATEWAY_URL` and tick **ask a model for the title**.

## Technical details

- **Privacy:** with a gateway set and the box ticked, the note goes to the gateway with the `x-forwarded-for` header or the connection address.
- **Limits:** a note is cut at 600 characters and capacity is held between 1 and 40 points.
- **Evaluation:** it runs the keyword rules on the first three notes with no network call. It does not test a model.
- **Last stage:** moving from production to iteration needs a fourth visit note.
- **Data:** the server keeps nothing between requests. Reloading the page starts again.
- **Not included:** sign-in, storage, real approvals and real packaging.
